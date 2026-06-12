import csv
import zipfile

from scripts.extract_core5_tool_archives import extract_archive, load_archives_from_many


def test_load_archives_from_many_accepts_tool_source_and_deduplicates(tmp_path):
    archive = tmp_path / "tool-main.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("tool-main/README.md", "tool")
    manifest_a = tmp_path / "a.csv"
    manifest_b = tmp_path / "b.csv"
    for manifest in [manifest_a, manifest_b]:
        with manifest.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=["function", "role", "path", "size_bytes"])
            writer.writeheader()
            writer.writerow(
                {
                    "function": "GRN",
                    "role": "tool_source",
                    "path": archive.as_posix(),
                    "size_bytes": archive.stat().st_size,
                }
            )

    archives = load_archives_from_many([manifest_a, manifest_b])

    assert len(archives) == 1
    assert archives[0].function == "GRN"
    assert archives[0].tool_name == "tool-main"


def test_extract_archive_writes_marker_for_new_function(tmp_path):
    archive = tmp_path / "tool-main.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("tool-main/README.md", "tool")
    manifest = tmp_path / "manifest.csv"
    with manifest.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["function", "role", "path", "size_bytes"])
        writer.writeheader()
        writer.writerow(
            {
                "function": "Cell_Type_Annotation",
                "role": "tool_source",
                "path": archive.as_posix(),
                "size_bytes": archive.stat().st_size,
            }
        )

    archives = load_archives_from_many([manifest])
    status = extract_archive(archives[0], tmp_path / "out")

    assert status == "extracted"
    assert (tmp_path / "out" / "Cell_Type_Annotation" / "tool-main" / ".spatialexplorer_extract_manifest").exists()
