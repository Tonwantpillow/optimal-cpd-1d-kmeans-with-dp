"""1-D optimal partitioning with Ω′ as the objective.

Ckmeans.1d.dp (Wang & Song, 2011) finds the partition of sorted values with the
smallest within-group sum of squares. This package keeps that idea and replaces
the objective with Ω′ of the CPD paper (PeerJ CS 2804, Eq. 2).

    evaluate_partition   Ω′ of any given partition
    optimal_partition    the partition into k groups with the highest Ω′
    grade                the complete rule: number of grades, partition, letters

Equal scores are never separated, and a grade may be left unused only when a
gap supports it.
"""

from ._evaluate import PartitionEvaluation, evaluate_partition
from ._grading import GradeResult, TiedGrading, TiedGradings, grade, place_labels
from ._search import OptimalPartition, optimal_partition

__all__ = ["GradeResult", "OptimalPartition", "PartitionEvaluation", "TiedGrading",
           "TiedGradings", "evaluate_partition", "grade", "optimal_partition",
           "place_labels"]
