"""P2 preparation tests. ALL checkpoint states are synthetic serialization fixtures.

No backward(), optimizer.step(), CUDA kernel or model training is executed here.
Counters in temporary fixture payloads are test values, not experiment results.
"""
from copy import deepcopy
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import torch
from pydantic import ValidationError

from source_code.common import ROOT, digest, file_sha
from source_code.training.backup import create_backup, verify_backup
from source_code.training.bundle import create_bundle, verify_transfer
from source_code.training.checkpoints import atomic_json, latest_checkpoint, load_resume, recover_run_pointers, save_checkpoint, verify_checkpoint
from source_code.training.config import BASE_SHA256, FormalConfig, SmokeConfig, load_config, planned_groups
from source_code.training.control import CostGuard, UncappedCostTracker, capture_rng, epoch_batches, learning_rate, require_training_device, restore_rng, run_lock
from source_code.training.metrics import masked_validation_loss

(ROOT / "tmp").mkdir(exist_ok=True)


def fixture_identity():
    return {"base_sha256": BASE_SHA256, "purpose": "synthetic_serialization_unit_test_not_training", "seed": 42}


def fixture_state(group=0, updates=0):
    return {"model": {"weight": torch.tensor([[1.25, 2.5], [3.75, 4.0]], dtype=torch.float32)},
            "optimizer": {"state": {0: {"step": torch.tensor(2.0), "exp_avg": torch.ones(2, 2), "exp_avg_sq": torch.full((2, 2), 3.0)}},
                          "param_groups": [{"params": [0], "lr": 1e-5}]},
            "scaler": {"scale": 65536.0, "growth_factor": 2.0, "backoff_factor": 0.5, "growth_interval": 2000, "_growth_tracker": 0},
            "progress": {"epoch": 0, "next_batch": group, "group_step": group, "optimizer_updates": updates},
            "rng": capture_rng(), "fixture_only": True}


class TrainingPolicyTests(unittest.TestCase):
    def test_formal_stage_is_explicit_and_stays_official_full_sft(self):
        config = load_config(ROOT / "source_code/configs/sft_formal_v1.json")
        self.assertIsInstance(config, FormalConfig)
        self.assertEqual((config.train_rows, config.validation_rows, planned_groups(config, config.train_rows)), (2000, 200, 1000))
        for values in [{"method": "grpo"}, {"from_weight": "pretrain"}, {"epochs": 4}, {"max_seq_len": 1024}, {"dataset_manifest_sha256": "unknown"}]:
            with self.assertRaises(ValidationError):
                FormalConfig.model_validate({**config.serialized(), **values})

    def test_user_waived_cap_keeps_unknown_billing_start_explicit(self):
        tracker = UncappedCostTracker(1.88, observed_start_utc="2026-12-04T14:41:01Z")
        self.assertIsNone(tracker.cap)
        self.assertIsNone(tracker.billing_start_timestamp)
        self.assertIn("actual rental start unknown", tracker.cost_basis)
        self.assertAlmostEqual(tracker.estimate(tracker.start + 3600), 1.88)
        self.assertTrue(tracker.permits(now=tracker.start + 1000000))

    def test_only_official_sft_and_smoke_configuration(self):
        config = load_config(ROOT / "source_code/configs/sft_smoke.json")
        self.assertEqual(planned_groups(config), 25)
        for values in [{"method": "grpo"}, {"from_weight": "pretrain"}, {"from_weight": "none"},
                       {"stage": "formal"}, {"epochs": 2}, {"max_seq_len": 1024}, {"batch_size": True}, {"learning_rate": float("nan")}]:
            with self.assertRaises(ValidationError):
                SmokeConfig.model_validate({**config.serialized(), **values})

    def test_cpu_and_mps_training_refused(self):
        for system, cuda in [("Darwin", False), ("Darwin", True), ("Linux", False)]:
            with self.assertRaisesRegex(RuntimeError, "restricted"):
                require_training_device(system, cuda)

    def test_execute_guard_precedes_model_and_optimizer(self):
        from source_code.training.train_sft import execute
        with patch("source_code.training.train_sft.require_training_device", side_effect=RuntimeError("guard")), \
             patch("source_code.training.train_sft.prepare") as prepare, patch("torch.optim.AdamW") as optimizer:
            with self.assertRaisesRegex(RuntimeError, "guard"):
                execute(SmokeConfig(), ROOT / "tmp/not-created", None)
            prepare.assert_not_called()
            optimizer.assert_not_called()

    def test_default_cli_only_preflights(self):
        from source_code.training.train_sft import main
        with tempfile.TemporaryDirectory(dir=ROOT / "tmp") as temp:
            path = Path(temp) / "fixture-preflight.json"
            with patch("sys.argv", ["train_sft", "--output", str(path)]), \
                 patch("source_code.training.train_sft.prepare", return_value=({"status": "fixture_only", "training_started": False}, None, None, None)), \
                 patch("source_code.training.train_sft.execute") as execute, patch("sys.stdout", new=io.StringIO()):
                main()
                execute.assert_not_called()
            self.assertFalse(json.loads(path.read_text())["training_started"])

    def test_local_batch_order_does_not_consume_global_rng(self):
        before = torch.get_rng_state().clone()
        first = epoch_batches(100, 8, 42, 0)
        self.assertTrue(torch.equal(before, torch.get_rng_state()))
        self.assertEqual(first, epoch_batches(100, 8, 42, 0))
        self.assertNotEqual(first, epoch_batches(100, 8, 42, 1))
        self.assertEqual(len(first[-1]), 4)
        self.assertEqual(sorted(i for batch in first for i in batch), list(range(100)))
        cut = 5
        self.assertEqual(first[cut:], epoch_batches(100, 8, 42, 0)[cut:])

    def test_warmup_is_one_based_and_final_lr_nonzero(self):
        self.assertAlmostEqual(learning_rate(1, 100, 1e-5, 0.1), 1e-6)
        self.assertAlmostEqual(learning_rate(10, 100, 1e-5, 0.1), 1e-5)
        self.assertAlmostEqual(learning_rate(100, 100, 1e-5, 0.1), 1e-6)

    def test_partial_accumulation_group_count(self):
        config = SmokeConfig(batch_size=8, accumulation_steps=3)
        self.assertEqual(planned_groups(config), 5)  # 13 minibatches -> 5 updates

    def test_cost_guard_uses_original_billing_time_and_reserve(self):
        guard = CostGuard(2.0, 1.0, "2026-01-01T00:00:00Z", reserve_seconds=180)
        start = datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp()
        self.assertTrue(guard.permits(now=start + 1619))
        self.assertFalse(guard.permits(now=start + 1620))
        self.assertAlmostEqual(guard.estimate(now=start + 1800), 1.0)
        with self.assertRaises(ValueError):
            guard.estimate(now=start - 60)
        for rate, cap in [(-1, 10), (0, 10), (1, 0), (float("nan"), 10)]:
            with self.assertRaises(ValueError):
                CostGuard(rate, cap, "2026-01-01T00:00:00Z")

    def test_validation_is_token_weighted_and_restores_model_mode(self):
        from types import SimpleNamespace
        class FixedLogits(torch.nn.Module):
            def forward(self, ids, labels):
                logits = torch.stack([ids.float(), -ids.float(), torch.zeros_like(ids).float()], dim=-1)
                loss = torch.nn.functional.cross_entropy(logits[:, :-1].reshape(-1, 3), labels[:, 1:].reshape(-1), ignore_index=-100)
                return SimpleNamespace(loss=loss)
        model = FixedLogits().train()
        rows = [(torch.tensor([0, 1, 2, 0]), torch.tensor([-100, 1, 2, -100])),
                (torch.tensor([2, 1, 0, 0]), torch.tensor([-100, 0, -100, -100]))]
        expected = torch.nn.functional.cross_entropy(torch.tensor([[0., 0., 0.], [1., -1., 0.], [2., -2., 0.]]), torch.tensor([1, 2, 0])).item()
        self.assertAlmostEqual(masked_validation_loss(model, rows, 1), expected, places=6)
        self.assertAlmostEqual(masked_validation_loss(model, rows, 2), expected, places=6)
        self.assertTrue(model.training)


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=ROOT / "tmp")
        self.run = Path(self.temp.name) / "synthetic-run"
        self.identity = fixture_identity()
        self.original_rng = capture_rng()

    def tearDown(self):
        restore_rng(self.original_rng)
        self.temp.cleanup()

    def save(self, group=0, updates=0):
        return save_checkpoint(self.run, fixture_state(group, updates), self.identity, 1.25)

    def test_weights_optimizer_scaler_and_rng_round_trip_safely(self):
        state = fixture_state()
        path = save_checkpoint(self.run, state, self.identity, 1.25)
        restored = load_resume(path, self.identity)
        self.assertTrue(torch.equal(state["model"]["weight"], restored["model"]["weight"]))
        self.assertTrue(torch.equal(restored["optimizer"]["state"][0]["exp_avg_sq"], torch.full((2, 2), 3.0)))
        self.assertEqual(restored["scaler"], state["scaler"])
        inference = torch.load(path / "weights.pth", weights_only=True)
        self.assertEqual(inference["weight"].dtype, torch.float16)
        self.assertEqual(restored["model"]["weight"].dtype, torch.float32)
        expected = (random.random(), np.random.random(), torch.rand(3))
        restore_rng(restored["rng"])
        actual = (random.random(), np.random.random(), torch.rand(3))
        self.assertEqual(expected[:2], actual[:2])
        self.assertTrue(torch.equal(expected[2], actual[2]))

    def test_immutable_versions_and_baseline_not_selected_as_trained(self):
        first = self.save()
        self.assertFalse((self.run / "best_trained.json").exists())
        with self.assertRaises(FileExistsError):
            self.save()
        second = self.save(5, 1)
        self.assertNotEqual(first, second)
        self.assertTrue(first.exists())
        self.assertEqual(latest_checkpoint(self.run), second)
        self.assertEqual(json.loads((self.run / "best_trained.json").read_text())["optimizer_updates"], 1)

    def test_corruption_detected_before_model_loading(self):
        path = self.save()
        with (path / "weights.pth").open("ab") as f:
            f.write(b"tamper")
        with self.assertRaisesRegex(ValueError, "integrity"):
            load_resume(path, self.identity)

    def test_identity_mismatch_refuses_resume(self):
        path = self.save()
        with self.assertRaisesRegex(ValueError, "identity changed"):
            load_resume(path, {**self.identity, "seed": 7})

    def test_failed_write_never_publishes_partial_checkpoint(self):
        original = self.save()
        with patch("torch.save", side_effect=OSError("synthetic disk error")):
            with self.assertRaises(OSError):
                self.save(5, 1)
        self.assertEqual(latest_checkpoint(self.run), original)
        self.assertFalse(list((self.run / "checkpoints").glob(".saving-*")))

    def test_exclusive_run_lock(self):
        with run_lock(self.run):
            with self.assertRaisesRegex(RuntimeError, "Another process"):
                with run_lock(self.run):
                    pass

    def test_interrupted_pointer_publish_recovers_newest_complete_version(self):
        first = self.save()
        def fail_latest(path, value):
            if Path(path).name == "latest.json":
                raise OSError("synthetic interruption after directory publish")
            return atomic_json(path, value)
        with patch("source_code.training.checkpoints.atomic_json", side_effect=fail_latest):
            with self.assertRaisesRegex(OSError, "after directory"):
                self.save(5, 1)
        self.assertEqual(latest_checkpoint(self.run), first)
        with run_lock(self.run):
            self.assertEqual(recover_run_pointers(self.run, self.identity), ["latest.json", "best_trained.json"])
            self.assertEqual(recover_run_pointers(self.run, self.identity), [])
        restored = load_resume(latest_checkpoint(self.run), self.identity)
        self.assertEqual(restored["progress"]["group_step"], 5)
        self.assertTrue(first.is_dir())

    def test_second_backup_hashes_and_stale_destination_detection(self):
        self.save()
        atomic_json(self.run / "context.json", {"identity": self.identity})
        atomic_json(self.run / "status.json", {"status": "synthetic_fixture_not_training"})
        destination = Path(self.temp.name) / "backup"
        receipt = create_backup(self.run, destination)
        self.assertEqual(receipt["status"], "PASS")
        self.assertFalse(receipt["inference_loading_checked"])
        self.assertEqual(verify_backup(destination, load_weights=False)["checkpoints_verified"], 1)
        self.save(5, 1)
        with self.assertRaisesRegex(FileExistsError, "older"):
            create_backup(self.run, destination)

    def test_backup_detects_tampered_metadata(self):
        self.save()
        atomic_json(self.run / "context.json", {"identity": self.identity})
        atomic_json(self.run / "status.json", {"status": "synthetic_fixture_not_training"})
        destination = Path(self.temp.name) / "backup"
        create_backup(self.run, destination)
        (destination / "status.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "integrity"):
            verify_backup(destination, load_weights=False)


class TransferTests(unittest.TestCase):
    def test_archive_deterministic_on_identical_fixture_inputs(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "tmp") as temp:
            folder = Path(temp)
            asset = folder / "explicitly_synthetic_asset.txt"
            asset.write_text("not a training bundle; serialization fixture\n")
            with patch("source_code.training.bundle.bundle_paths", return_value=[asset]):
                first = create_bundle(folder / "a.tar.gz", folder / "a.json")
                second = create_bundle(folder / "b.tar.gz", folder / "b.json")
            self.assertEqual(first["sha256"], second["sha256"])

    def test_oracles_forbidden_in_transfer(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "tmp") as temp:
            path = Path(temp) / "oracles/test.jsonl"
            path.parent.mkdir()
            path.write_text("{}\n")
            with patch("source_code.training.bundle.bundle_paths", return_value=[path]):
                with self.assertRaisesRegex(ValueError, "forbidden"):
                    create_bundle(Path(temp) / "invalid.tar.gz", Path(temp) / "invalid.json")


if __name__ == "__main__":
    unittest.main()
