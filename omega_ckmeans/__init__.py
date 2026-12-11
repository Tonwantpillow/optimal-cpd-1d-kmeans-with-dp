"""1-D optimal partitioning with Ω′ as the objective.

Ckmeans.1d.dp (Wang & Song, 2011) finds the partition of sorted values with the
smallest within-group sum of squares. This package keeps that idea and replaces
the objective with Ω′ of the CPD paper (PeerJ CS 2804, Eq. 2).

    evaluate_partition   Ω′ of any given partition
    optimal_partition    the partition into k groups with the highest Ω′
    grade                the complete rule: number of grades, partition, letters
    check_input          the checks of grade alone, before any search
    compare_omega        which of two evaluated partitions has the higher Ω′, exactly

Equal scores are never separated, and a grade may be left unused only when a
gap supports it.
"""

from ._evaluate import PartitionEvaluation, compare_omega, evaluate_partition
from ._grading import (GradeResult, InputCheck, TiedGrading, TiedGradings, check_input, grade,
                       place_labels)
from ._search import OptimalPartition, optimal_partition

__all__ = ["GradeResult", "InputCheck", "OptimalPartition", "PartitionEvaluation", "TiedGrading",
           "TiedGradings", "check_input", "compare_omega", "evaluate_partition", "grade",
           "optimal_partition", "place_labels"]
