from dataclasses import dataclass
from pathlib import Path
import yaml


@dataclass
class TitleConfig:
    heading: str = ""
    byline: str = ""
    link_text: str = ""
    link_url: str = ""
    reserved_box_width: float = 380
    reserved_box_height: float = 220


@dataclass
class LayoutConfig:
    page_width: float = 612
    page_height: float = 792
    margin: float = 24
    padding: float = 6
    row_height_min: float = 130
    row_height_target: float = 200
    row_height_max: float = 260
    embed_dpi: float = 144
    max_bottom_whitespace_fraction: float = 0.25


@dataclass
class BurstConfig:
    hash_distance_threshold: int = 14


@dataclass
class SelectionConfig:
    text_detection: bool = True
    text_word_count_threshold: int = 5


@dataclass
class Config:
    title: TitleConfig
    layout: LayoutConfig
    burst: BurstConfig
    selection: SelectionConfig


def load_config(path: Path) -> Config:
    raw = yaml.safe_load(Path(path).read_text())
    return Config(
        title=TitleConfig(**raw.get("title", {})),
        layout=LayoutConfig(**raw.get("layout", {})),
        burst=BurstConfig(**raw.get("burst", {})),
        selection=SelectionConfig(**raw.get("selection", {})),
    )
