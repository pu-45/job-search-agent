"""One module per job source."""
from . import ashby, greenhouse, lever, wttj

ATS = {"greenhouse": greenhouse, "lever": lever, "ashby": ashby}

__all__ = ["ATS", "ashby", "greenhouse", "lever", "wttj"]
