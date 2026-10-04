"""1-D optimal partitioning with Ω′ as the objective.

Ckmeans.1d.dp (Wang & Song, 2011) finds the partition of sorted values with the
smallest within-group sum of squares. This package keeps that idea and replaces
the objective with Ω′ of the CPD paper (PeerJ CS 2804, Eq. 2).

    evaluate_partition   Ω′ of any given partition
    optimal_partition    the partition into k groups with the highest Ω′
    grade                the complete rule: number of grades, partition, letters

The decisions behind the method are recorded in docs/analysis/04 to 09.
"""

from ._evaluate import PartitionEvaluation, evaluate_partition
from ._grading import GradeResult, grade, place_labels
from ._search import OptimalPartition, TooManyTiedPartitions, optimal_partition

__all__ = ["GradeResult", "OptimalPartition", "PartitionEvaluation",
           "TooManyTiedPartitions", "evaluate_partition", "grade",
           "optimal_partition", "place_labels"]
