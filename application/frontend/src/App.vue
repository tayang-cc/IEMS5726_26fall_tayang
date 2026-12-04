<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import ResultCard from "./ResultCard.vue";
import DataExplorer from "./DataExplorer.vue";
import { api, money, type Constraints, type Poi, type Trace } from "./types";

const tab = ref("planner"),
  busy = ref(false),
  error = ref(""),
  health = ref<any>(null),
  pois = ref<Poi[]>([]),
  stats = ref<any>(null),
  metrics = ref<any>(null);
const request = ref(
  "我想在北京玩一天，09:00到18:00，预算300元，喜欢历史文化。安排3个景点。",
);
const form = ref<Constraints>({
  city: "北京",
  budget_cents: 30000,
  start_time: "09:00",
  end_time: "18:00",
  min_stops: 3,
  max_stops: 3,
  preferences: ["culture"],
  required_ids: [],
  excluded_ids: [],
});
const selectedModel = ref("sft"),
  result = ref<Trace | null>(null),
  parseNote = ref("Review the constraints below before running the model.");
const replays = ref<any[]>([]),
  replayId = ref(""),
  arena = ref<any>(null),
  arenaSource = ref("REPLAY · test-001"),
  arenaRequest = ref("");
const normalized = computed(
  () =>
    `北京 · ${form.value.start_time}–${form.value.end_time} · ${form.value.min_stops} stops · ${money(form.value.budget_cents)}`,
);
const budget = computed({
  get: () => form.value.budget_cents / 100,
  set: (n: number) => {
    form.value.budget_cents = Math.round(n * 100);
  },
});
const stopCount = computed({
  get: () => form.value.min_stops,
  set: (n: number) => {
    form.value.min_stops = n;
    form.value.max_stops = n;
  },
});
const required = computed({
  get: () => form.value.required_ids[0] ?? "",
  set: (v: string) => {
    form.value.required_ids = v ? [v] : [];
  },
});
const categoryNames: Record<string, string> = {
  culture: "Culture",
  nature: "Nature",
  art: "Art",
};
const titles: Record<string, string> = {
  planner: "Travel Planner",
  arena: "Model Arena",
  analytics: "Data & Experiments",
};
async function action(job: () => Promise<void>) {
  if (busy.value) return;
  busy.value = true;
  error.value = "";
  try {
    await job();
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e);
  } finally {
    busy.value = false;
  }
}
async function parse() {
  await action(async () => {
    const r = await api("/parse", { text: request.value });
    form.value = { ...form.value, ...r.constraints };
    parseNote.value = r.issues.length
      ? r.issues.join(" ")
      : "Explicit fields applied. Review them below; the model will receive the confirmed constraints.";
  });
}
async function plan() {
  await action(async () => {
    result.value = await api<Trace>("/plan", {
      constraints: form.value,
      model: selectedModel.value,
    });
  });
}
async function loadReplay() {
  if (!replayId.value) return;
  await action(async () => {
    const r = await api("/replays/" + replayId.value);
    arena.value = r.models;
    arenaRequest.value = r.task.utterance;
    arenaSource.value = "REPLAY · test-001";
  });
}
async function compareLive() {
  await action(async () => {
    const r = await api("/compare", { constraints: form.value, model: "sft" });
    arena.value = { E1: r.official, E2: r.sft };
    arenaRequest.value = r.sft.request;
    arenaSource.value = "LIVE · confirmed Planner constraints";
  });
}
onMounted(async () => {
  await action(async () => {
    [health.value, pois.value, stats.value] = await Promise.all([
      api("/health"),
      api<Poi[]>("/attractions"),
      api("/dataset/stats"),
    ]);
    try {
      metrics.value = await api("/metrics");
      replays.value = await api("/replays");
      replayId.value = replays.value[0]?.task_id ?? "";
    } catch {
      parseNote.value =
        "Evaluation artifacts are still being prepared; live planning remains available.";
    }
  });
});
const rate = (r: any) =>
  r?.denominator
    ? `${(r.fraction * 100).toFixed(1)}% (${r.numerator}/${r.denominator})`
    : "—";
</script>
<template>
  <div class="shell">
    <aside class="sidebar">
      <a class="brand" href="#" @click.prevent="tab = 'planner'"
        ><span class="brand-mark">m<span>↗</span></span>
        <div>minimind<span>TRAVEL LAB</span></div></a
      >
      <div class="workspace-tag">BEIJING / ONE DAY</div>
      <nav>
        <button
          v-for="(title, key) in titles"
          :key="key"
          @click="tab = key"
          :class="{ active: tab === key }"
        >
          <span>{{
            key === "planner" ? "◇" : key === "arena" ? "◫" : "▥"
          }}</span>{{ title }}
        </button>
      </nav>
      <div class="sidebar-bottom">
        <span class="status-dot"></span> Runs on your Mac
        <p>64M parameters.<br />No remote GPU or LLM API.</p>
        <small>CUHK · IEMS5726A<br />Course project / 2026</small>
      </div>
    </aside>
    <main>
      <header class="topbar">
        <span
          >{{ titles[tab] }} <span class="slash">/</span> MiniMind-Travel</span
        >
        <div class="top-status">
          <span class="status-dot"></span
          >{{ health ? "LOCAL CPU · FP32" : "CONNECTING" }}
        </div>
      </header>
      <div class="page">
        <div class="page-intro">
          <div>
            <span class="eyebrow">SMALL MODEL. REAL TOOL CALLS.</span>
            <h1>
              {{
                tab === "planner"
                  ? "A day in Beijing."
                  : tab === "arena"
                    ? "See what SFT changes."
                    : "Follow the evidence."
              }}
            </h1>
            <p>
              {{
                tab === "planner"
                  ? "Plan locally. Explore a route, its costs, and the decisions behind it."
                  : tab === "arena"
                    ? "Compare the official model and Travel-SFT with the same tools and constraints."
                    : "Real data, saved training logs, and independent task evaluation."
              }}
            </p>
          </div>
          <span class="version-pill">formal-001 <span>DOMAIN SFT</span></span>
        </div>
        <div v-if="error" class="error-banner" role="alert">
          {{ error
          }}<button @click="error = ''" aria-label="Dismiss error">×</button>
        </div>
        <div v-if="busy" class="busy-banner" role="status">
          <span class="spinner"></span>Working locally. Model inference can take
          a few seconds; this page will show the real result.
        </div>
        <section v-if="tab === 'planner'" class="planner-layout">
          <div class="panel request-panel">
            <div class="section-heading">
              <span class="step-label">01</span>
              <h2>Your day, your constraints</h2>
            </div>
            <label for="request">Natural language request</label
            ><textarea
              id="request"
              v-model="request"
              rows="4"
              maxlength="2000"
            ></textarea
            ><button class="text-button" :disabled="busy" @click="parse">
              Apply explicit fields <span>↗</span>
            </button>
            <p class="field-note">{{ parseNote }}</p>
            <div class="divider"></div>
            <div class="two-col">
              <label
                >Budget · RMB<input
                  type="number"
                  min="0"
                  max="10000"
                  step="1"
                  v-model.number="budget" /></label
              ><label
                >Attractions<select v-model.number="stopCount">
                  <option :value="2">2 stops</option>
                  <option :value="3">3 stops</option>
                  <option :value="4">4 stops</option>
                </select></label
              ><label
                >Start<input type="time" v-model="form.start_time" /></label
              ><label
                >Finish by<input type="time" v-model="form.end_time"
              /></label>
            </div>
            <fieldset>
              <legend>Interests · soft preferences</legend>
              <label
                class="check-label"
                v-for="(name, key) in categoryNames"
                :key="key"
                ><input
                  type="checkbox"
                  :value="key"
                  v-model="form.preferences"
                />{{ name }}</label
              >
            </fieldset>
            <label
              >Must include · optional<select v-model="required">
                <option value="">No required attraction</option>
                <option v-for="p in pois" :key="p.id" :value="p.id">
                  {{ p.name }}
                </option>
              </select></label
            ><label
              >Exclude · optional<select
                v-model="form.excluded_ids"
                multiple
                class="exclusion-select"
                aria-label="Excluded attractions"
              >
                <option v-for="p in pois" :key="p.id" :value="p.id">
                  {{ p.name }}
                </option>
              </select></label
            >
            <p class="field-note">
              ⌘ / Ctrl + click to select multiple exclusions. Up to 8.
            </p>
            <label
              >Planning model<select v-model="selectedModel">
                <option value="sft">Travel-SFT · formal-001</option>
                <option value="official">Official MiniMind-3</option>
                <option value="sft_repaired">
                  Travel-SFT + system finalization
                </option>
              </select></label
            ><button class="primary-button" :disabled="busy" @click="plan">
              {{ busy ? "Running locally…" : "Generate a real plan" }}
              <span>→</span>
            </button>
            <p class="field-note">
              The model receives the confirmed fields above as a Chinese
              request. Tools enforce these exact limits.
            </p>
          </div>
          <div class="planner-output">
            <div class="route-summary">
              <span class="eyebrow">CURRENT INPUTS</span
              ><strong>{{ normalized }}</strong>
            </div>
            <ResultCard
              v-if="result"
              :trace="result"
              :pois="pois"
              :title="
                result.model === 'official'
                  ? 'Official MiniMind-3'
                  : result.model === 'sft_repaired'
                    ? 'Travel-SFT + system finalization'
                    : 'Travel-SFT'
              "
              source="LIVE · LOCAL INFERENCE"
            />
            <div v-else class="welcome-panel">
              <div class="abstract-map">
                <svg viewBox="0 0 400 180" aria-hidden="true">
                  <path
                    d="M40 130 Q140 20 210 90 T360 40"
                    fill="none"
                    stroke="#d0ded6"
                    stroke-width="3"
                    stroke-dasharray="8 8"
                  />
                  <circle cx="40" cy="130" r="12" fill="#e77c51" />
                  <circle cx="210" cy="90" r="12" fill="#153e35" />
                  <circle cx="360" cy="40" r="12" fill="#153e35" />
                </svg>
              </div>
              <span class="eyebrow">READY WHEN YOU ARE</span>
              <h2>A route with a trace.</h2>
              <p>
                Confirm your request, then let a small local model search
                attractions, inspect details, and submit its own route for
                validation.
              </p>
              <div class="welcome-points">
                <span>01 <b>Real model output</b></span
                ><span>02 <b>Visible tool activity</b></span
                ><span>03 <b>Independent checks</b></span>
              </div>
            </div>
            <div class="snapshot-note">
              <b>About this travel snapshot</b>
              <p>
                Ticket prices and opening hours are static. Transport between
                attractions is estimated; meals, hotels and first/last-mile
                travel are excluded. The map is schematic.
              </p>
            </div>
          </div>
        </section>
        <section v-if="tab === 'arena'">
          <div class="panel arena-controls">
            <div>
              <span class="eyebrow">LOCKED TEST REPLAY</span>
              <h2>Same task. Two models.</h2>
            </div>
            <label
              >Choose a recorded task<select v-model="replayId">
                <option
                  v-for="r in replays"
                  :key="r.task_id"
                  :value="r.task_id"
                >
                  {{ r.task_id }} · {{ r.utterance.slice(0, 52) }}…
                </option>
              </select></label
            ><button
              class="primary-button"
              :disabled="busy || !replayId"
              @click="loadReplay"
            >
              Load replay →</button
            ><button
              class="secondary-button"
              :disabled="busy"
              @click="compareLive"
            >
              Compare live with Planner inputs
            </button>
            <p class="field-note">
              Replay shows actual frozen test outputs. Live comparison runs both
              local models sequentially with the confirmed Planner constraints.
            </p>
          </div>
          <p v-if="arenaRequest" class="actual-request">
            <b>Request used</b> {{ arenaRequest }}
          </p>
          <div v-if="arena" class="arena-grid">
            <ResultCard
              :trace="arena.E1"
              :pois="pois"
              title="Official MiniMind-3"
              :source="arenaSource"
            /><ResultCard
              :trace="arena.E2"
              :pois="pois"
              title="Travel-SFT · formal-001"
              :source="arenaSource"
            />
          </div>
          <div v-else class="panel muted padded">
            Load a saved task or run a live comparison. Failures remain visible
            alongside valid plans.
          </div>
          <details v-if="arena?.E3" class="panel padded">
            <summary>System finalization · separate from SFT</summary>
            <ResultCard
              :trace="arena.E3"
              :pois="pois"
              title="E3 · SFT + system finalization"
              :source="arenaSource"
            />
          </details>
        </section>
        <section v-if="tab === 'analytics' && stats">
          <div class="stat-grid">
            <article
              v-for="[value, label] in [
                [stats.pois, 'Beijing attractions'],
                [stats.splits.train, 'Training trajectories'],
                [stats.splits.val, 'Validation rows'],
                [stats.splits.test, 'Independent test tasks'],
              ]"
              :key="String(label)"
              class="stat-card"
            >
              <span class="eyebrow">{{ label }}</span><strong>{{
                value
              }}</strong>
            </article>
          </div>
          <DataExplorer />
          <div class="analytics-grid">
            <article class="panel padded">
              <span class="eyebrow">DATASET EXPLORER</span>
              <h2>One city. A fixed snapshot.</h2>
              <div
                class="category-row"
                v-for="(count, key) in stats.categories"
                :key="key"
              >
                <span>{{ categoryNames[key] }}</span>
                <div>
                  <i
                    :style="{ width: (Number(count) / stats.pois) * 100 + '%' }"
                  ></i>
                </div>
                <b>{{ count }}</b>
              </div>
              <p>
                {{ stats.zero_price_unverified }} zero-price records remain
                unverified.
                {{ stats.estimated_transport_legs.toLocaleString() }}
                inter-attraction legs are estimates.
              </p>
              <p class="field-note">
                {{ stats.snapshot }} · {{ stats.source }}
              </p>
              <details>
                <summary>Token and mask audit</summary>
                <pre>{{ JSON.stringify(stats.token_report, null, 2) }}</pre>
              </details>
            </article>
            <article class="panel padded" v-if="metrics">
              <span class="eyebrow">TRAINING ANALYTICS / formal-001</span>
              <h2>1,000 actual updates.</h2>
              <div class="training-stats">
                <span
                  ><b
                    >{{ metrics.training.process_wall_seconds.toFixed(2) }}s</b
                  >
                  training process</span
                ><span
                  ><b
                    >{{
                      (
                        metrics.training.peak_cuda_allocated_bytes /
                        1024 ** 3
                      ).toFixed(2)
                    }}
                    GiB</b
                  >
                  peak CUDA allocated</span
                ><span><b>2 epochs</b> official 64M start</span>
              </div>
              <p>
                Full-parameter SFT only. No pretraining or RL. Validation NLL is
                a token metric; task success is measured separately below.
              </p>
              <p class="field-note">
                Hourly rate ¥1.88. Process interval ≈¥{{
                  metrics.training.cost.training_process_interval_estimate_yuan.toFixed(
                    4,
                  )
                }}; full rental invoice unavailable. This is not total project
                cost.
              </p>
            </article>
          </div>
          <template v-if="metrics"
            ><article class="panel figure-panel">
              <div class="section-heading">
                <span class="step-label">02</span>
                <h2>Actual training history</h2>
              </div>
              <img
                :src="'/api/figures/training_loss'"
                alt="Actual training minibatch and validation masked-token loss against optimizer updates"
              />
            </article>
            <article class="panel padded">
              <span class="eyebrow"
                >INDEPENDENT EVALUATION / {{ metrics.evaluation_id }}</span
              >
              <h2>Task outcomes, with denominators.</h2>
              <div class="table-scroll">
                <table class="evaluation-table">
                  <thead>
                    <tr>
                      <th>Mode</th>
                      <th>Feasible success</th>
                      <th>Correct refusal</th>
                      <th>Mean / P95</th>
                      <th>Tool JSON valid</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="(m, key) in metrics.evaluation.modes" :key="key">
                      <th>{{ key }}</th>
                      <td>{{ rate(m.feasible_task_success) }}</td>
                      <td>{{ rate(m.infeasible_correct_refusal) }}</td>
                      <td>
                        {{
                          m.latency_seconds_excludes_load_warmup.mean.toFixed(
                            2,
                          )
                        }}s /
                        {{
                          m.latency_seconds_excludes_load_warmup.p95.toFixed(2)
                        }}s
                      </td>
                      <td>{{ rate(m.tool_json_valid) }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <p class="field-note">
                E0 is an offline expert reference. E1 is official MiniMind; E2
                is Travel-SFT; E3 reuses E2 plus explicit system finalization.
                CPU FP32, greedy, ≤5 tools. Failed tasks remain in denominators.
                Latency excludes loading and warmup.
              </p>
            </article>
            <div class="analytics-grid">
              <article class="panel figure-panel">
                <img
                  :src="'/api/figures/task_success'"
                  alt="Feasible success and correct refusal counts by model"
                />
              </article>
              <article class="panel figure-panel">
                <img
                  :src="'/api/figures/task_latency'"
                  alt="Actual mean and P95 Mac task latency by model"
                />
              </article>
            </div>
            <details class="panel padded">
              <summary>Full metrics and failure strata</summary>
              <pre>{{ JSON.stringify(metrics.evaluation, null, 2) }}</pre>
            </details></template
          >
          <p v-else class="notice">
            Full test evaluation is still running. No final test metrics are
            displayed.
          </p>
        </section>
        <footer>
          MiniMind-Travel · Official MiniMind-3 + domain SFT
          <span>Offline snapshot / estimated transport / no bookings</span>
        </footer>
      </div>
    </main>
  </div>
</template>
