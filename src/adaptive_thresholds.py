
import math


def adaptive_displacement(
    width,
    height,
    reference_width=1920,
    reference_height=1080,
    reference_displacement=50
):

    if width <= 0 or height <= 0:
        raise ValueError("Resolution invalide")

    if reference_width <= 0 or reference_height <= 0:
        raise ValueError("Resolution de reference invalide")

    if reference_displacement <= 0:
        raise ValueError("Deplacement de reference invalide")

    current_diagonal = math.hypot(
        width,
        height
    )

    reference_diagonal = math.hypot(
        reference_width,
        reference_height
    )

    displacement = (
        reference_displacement
        * current_diagonal
        / reference_diagonal
    )

    return displacement
