"""Check the generated report package, text, notes and evidence identities."""
import argparse
import json
import re
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET

from pypdf import PdfReader

from source_code.common import ROOT, file_sha, write_json


NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def verify(work, output, identity, destination):
    work, output = Path(work), Path(output)
    manifest = json.loads((work / "document_manifest.json").read_text())
    docx = output / "MiniMind_Travel_Report.docx"
    pdf = output / "MiniMind_Travel_Report.pdf"
    assert file_sha(docx) == manifest["sha256"]
    assert file_sha(work / "report_data.json") == manifest["data_sha256"]
    for key, name in [("builder_sha256", "build_report.py"), ("layout_helper_sha256", "document.py")]:
        assert file_sha(ROOT / "source_code/reporting" / name) == manifest[key]
    assert file_sha(work / "figure_manifest.json") == manifest["figure_manifest_sha256"]
    data = json.loads((work / "report_data.json").read_text())
    for name, sha in data["input_hashes"].items():
        assert file_sha(ROOT / name) == sha, name
    reader = PdfReader(pdf)
    text_by_page = [page.extract_text() for page in reader.pages]
    assert len(reader.pages) == 12
    assert all(len(text.split()) >= 180 for text in text_by_page)
    text = "\n".join(text_by_page)
    assert identity["name"] in text_by_page[0] and identity["student_id"] in text_by_page[0]
    assert not re.search(r"group\s*(?:number|no\.|#)", text_by_page[0], re.I)
    forbidden = re.compile(r"\b(?:AI|Codex|ChatGPT|OpenAI)\b|as an? (?:AI|language model)|:codex-file-citation", re.I)
    assert not forbidden.search(text)
    assert not re.search(r"\b(?:TODO|TBD|FIXME|placeholder|draft)\b|\[insert", text, re.I)
    for value in ["49/170", "23/30", "72/200", "26/30", "75/200", "112", "98", "2,781", "6.56 GiB", "Apple M1 Pro", "32 GiB"]:
        assert value in text, value
    for number in range(1, 11):
        assert f"Figure {number}." in text and f"Table {number}." in text
    with ZipFile(docx) as archive:
        document = ET.fromstring(archive.read("word/document.xml"))
        notes = ET.fromstring(archive.read("word/footnotes.xml"))
        refs = [node.attrib[f"{{{NS['w']}}}id"] for node in document.findall(".//w:footnoteReference", NS)]
        ids = [node.attrib[f"{{{NS['w']}}}id"] for node in notes.findall("w:footnote", NS)
               if int(node.attrib[f"{{{NS['w']}}}id"]) > 0]
        assert refs == ids == [str(i) for i in range(1, 8)]
        assert len(document.findall(".//w:tbl", NS)) == 10
        images = [name for name in archive.namelist() if name.startswith("word/media/")]
        assert len(images) == 10
        from hashlib import sha256
        embedded = {sha256(archive.read(name)).hexdigest() for name in images}
        expected = {file_sha(path) for path in (work / "figures").glob("*.png")}
        expected.update(data["input_hashes"][name] for name in [
            "results/p5_app/browser-005/planner_live.png",
            "results/recording_readiness/recording-001/arena_live_compare.png"])
        assert embedded == expected
        for name in archive.namelist():
            if name.endswith((".xml", ".rels")):
                assert not forbidden.search(archive.read(name).decode()), name
    assert not forbidden.search(str(reader.metadata))
    result = {
        "status": "STRUCTURAL_AND_TEXT_CHECKS_PASS",
        "pages": len(reader.pages), "page_word_counts": [len(t.split()) for t in text_by_page],
        "native_footnotes": len(ids), "tables": 10, "figures_and_screenshots": 10,
        "term_and_placeholder_scan_pass": True, "cover_matches_user_details": True,
        "no_group_number_on_cover": True, "embedded_images_match_verified_originals": True,
        "historical_test_artifacts_verified": data["historical_test_artifacts_verified"],
        "original_source_files_verified": data["original_source_files_verified"],
        "denominator_audit": data["denominator_audit"],
        "deliverables": {str(path.relative_to(ROOT)): {"bytes": path.stat().st_size, "sha256": file_sha(path)}
                         for path in [docx.resolve(), pdf.resolve()]},
        "visual_review_required_separately": True,
        "receipt_attached": False, "receipt_pending_user": True,
        "training_started": False, "model_inference_started": False,
        "published_or_submitted": False,
    }
    write_json(destination, result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--identity", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.work, args.output, json.loads(args.identity.read_text()), args.evidence)
    print(json.dumps({key: result[key] for key in ["status", "pages", "native_footnotes", "tables", "figures_and_screenshots"]}))
