"""
Hard-negative mining utilities.

TODO: Implement after v1 model is trained and deployed.

Planned functionality:
- Run inference on unlabeled data
- Identify high-confidence false positives/negatives
- Export mined examples for human review
- Convert reviewed examples to training format
"""

from pathlib import Path
from typing import List, Dict, Any, Optional


def mine_hard_negatives(
    model_path: str,
    data_source: str,
    output_dir: str,
    threshold: float = 0.5,
    max_examples: int = 1000,
) -> List[Dict[str, Any]]:
    """
    Mine hard negatives from a data source using a trained model.

    Args:
        model_path: Path to the trained model
        data_source: Path to unlabeled data (or data source identifier)
        output_dir: Directory to save mined examples
        threshold: Classification threshold (examples near this are "hard")
        max_examples: Maximum number of examples to mine

    Returns:
        List of mined examples with predictions

    TODO: Implement
    """
    raise NotImplementedError("Hard-negative mining not yet implemented")


def identify_uncertain_predictions(
    predictions: List[float],
    uncertainty_range: tuple = (0.4, 0.6),
) -> List[int]:
    """
    Identify predictions that fall within the uncertainty range.

    Args:
        predictions: List of prediction probabilities
        uncertainty_range: Tuple of (min, max) for uncertain predictions

    Returns:
        List of indices for uncertain predictions

    TODO: Implement
    """
    raise NotImplementedError("Uncertainty identification not yet implemented")


def export_for_review(
    examples: List[Dict[str, Any]],
    output_path: str,
    format: str = "json",
) -> Path:
    """
    Export mined examples for human review.

    Args:
        examples: List of examples to review
        output_path: Path to save exported file
        format: Output format (json, csv, etc.)

    Returns:
        Path to exported file

    TODO: Implement
    """
    raise NotImplementedError("Export for review not yet implemented")
