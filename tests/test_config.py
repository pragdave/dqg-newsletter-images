from pathlib import Path
from dqg_newsletter.config import load_config

def test_load_config_reads_all_sections(tmp_path):
    config_path = tmp_path / "config.yaml"
    config_path.write_text("""
title:
  heading: "May Meeting Photos"
  byline: "Emanda Johnson"
  link_text: "May 2026 Meeting Photos"
  link_url: "https://example.com/photos"
  reserved_box_width: 380
  reserved_box_height: 220
layout:
  page_width: 612
  page_height: 792
  margin: 24
  padding: 6
  row_height_min: 130
  row_height_target: 200
  row_height_max: 260
  embed_dpi: 144
burst:
  hash_distance_threshold: 8
selection:
  text_detection: true
  text_word_count_threshold: 5
""")
    config = load_config(config_path)

    assert config.title.heading == "May Meeting Photos"
    assert config.title.reserved_box_width == 380
    assert config.layout.page_width == 612
    assert config.layout.row_height_target == 200
    assert config.burst.hash_distance_threshold == 8
    assert config.selection.text_detection is True
