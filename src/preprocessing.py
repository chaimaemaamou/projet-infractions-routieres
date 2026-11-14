import cv2


def validate_frame(frame):
    """Vérifie qu'une image est valide."""

    if frame is None:
        raise ValueError("Image invalide : aucune image reçue.")

    if frame.size == 0:
        raise ValueError("Image invalide : image vide.")

    if len(frame.shape) not in (2, 3):
        raise ValueError("Format d'image non pris en charge.")

    return True


def validate_dimensions(width, height):
    """Vérifie les dimensions demandées."""

    if not isinstance(width, int) or not isinstance(height, int):
        raise ValueError("La largeur et la hauteur doivent être des entiers.")

    if width <= 0 or height <= 0:
        raise ValueError("La largeur et la hauteur doivent être positives.")


def resize_frame(frame, width=640, height=480):
    """Redimensionne une image."""

    validate_frame(frame)
    validate_dimensions(width, height)

    original_height, original_width = frame.shape[:2]

    if width < original_width or height < original_height:
        interpolation = cv2.INTER_AREA
    else:
        interpolation = cv2.INTER_LINEAR

    return cv2.resize(
        frame,
        (width, height),
        interpolation=interpolation
    )


def convert_to_grayscale(frame):
    """Convertit une image BGR en niveaux de gris."""

    validate_frame(frame)

    if len(frame.shape) != 3 or frame.shape[2] != 3:
        raise ValueError("L'image doit être au format couleur BGR.")

    return cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)


def preprocess_frame(frame, width=640, height=480):
    """
    Prépare une image pour le traitement suivant.

    Retourne une image BGR redimensionnée,
    prête à être transmise au module de détection M2.
    """

    validate_frame(frame)
    validate_dimensions(width, height)

    if len(frame.shape) != 3 or frame.shape[2] != 3:
        raise ValueError("L'image d'entrée doit être au format couleur BGR.")

    return resize_frame(frame, width, height)


def letterbox_frame(frame, width=640, height=480):
    """Redimensionne avec marges et décrit la transformation appliquée."""
    validate_frame(frame)
    validate_dimensions(width, height)

    if len(frame.shape) != 3 or frame.shape[2] != 3:
        raise ValueError("L'image doit être au format couleur BGR.")

    source_height, source_width = frame.shape[:2]
    ratio = min(width / source_width, height / source_height)
    resized_width = max(1, min(width, round(source_width * ratio)))
    resized_height = max(1, min(height, round(source_height * ratio)))

    resized = resize_frame(frame, resized_width, resized_height)

    left = (width - resized_width) // 2
    right = width - resized_width - left
    top = (height - resized_height) // 2
    bottom = height - resized_height - top

    output = cv2.copyMakeBorder(
        resized, top, bottom, left, right,
        cv2.BORDER_CONSTANT, value=(114, 114, 114)
    )

    transform = {
        "mode": "letterbox",
        "input_width": source_width,
        "input_height": source_height,
        "resized_width": resized_width,
        "resized_height": resized_height,
        "scale_x": resized_width / source_width,
        "scale_y": resized_height / source_height,
        "pad_left": left,
        "pad_top": top,
        "pad_right": right,
        "pad_bottom": bottom
    }
    return output, transform
