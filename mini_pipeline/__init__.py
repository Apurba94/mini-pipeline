"""A tiny make-like pipeline runner that re-runs steps only when inputs change."""
from .core import Pipeline, Step, load_pipeline

__version__ = "0.1.0"
__all__ = ["Pipeline", "Step", "load_pipeline"]
