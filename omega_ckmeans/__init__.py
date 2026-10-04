"""1-D optimal partitioning with Ω′ as the objective.

Ckmeans.1d.dp (Wang & Song, 2011) finds the partition of sorted values with the
smallest within-group sum of squares. This package keeps that idea and replaces
the objective with Ω′ of the CPD paper (PeerJ CS 2804, Eq. 2).

The decisions behind the method are recorded in docs/analysis/04 to 09.
"""

from ._evaluate import PartitionEvaluation, evaluate_partition
from ._search import OptimalPartition, TooManyTiedPartitions, optimal_partition

__all__ = ["OptimalPartition", "PartitionEvaluation", "TooManyTiedPartitions",
           "evaluate_partition", "optimal_partition"]
