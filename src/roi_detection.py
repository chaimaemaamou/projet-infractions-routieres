from time import perf_counter


class ROIDetector:

    def __init__(
        self,
        detector,
        rois,
        confidence=0.15,
        image_size=640,
        iou_threshold=0.45
    ):

        self.detector = detector
        self.rois = rois
        self.confidence = confidence
        self.image_size = image_size
        self.iou_threshold = iou_threshold

        if not 0 < confidence <= 1:
            raise ValueError("Confiance ROI invalide")

        if image_size <= 0 or image_size % 32 != 0:
            raise ValueError("Taille inference ROI invalide")

        if not 0 < iou_threshold < 1:
            raise ValueError("Seuil IoU invalide")

    # ==========================================
    # CALCUL DE L'IOU
    # ==========================================

    @staticmethod
    def calculate_iou(box_a, box_b):

        x1 = max(box_a[0], box_b[0])
        y1 = max(box_a[1], box_b[1])
        x2 = min(box_a[2], box_b[2])
        y2 = min(box_a[3], box_b[3])

        intersection = (
            max(0, x2 - x1)
            * max(0, y2 - y1)
        )

        area_a = (
            (box_a[2] - box_a[0])
            * (box_a[3] - box_a[1])
        )

        area_b = (
            (box_b[2] - box_b[0])
            * (box_b[3] - box_b[1])
        )

        union = area_a + area_b - intersection

        if union <= 0:
            return 0.0

        return intersection / union

    # ==========================================
    # SUPPRESSION DES DOUBLONS
    # ==========================================

    def merge_detections(self, detections):

        ordered = sorted(
            detections,
            key=lambda d: d["confidence"],
            reverse=True
        )

        selected = []

        for detection in ordered:
            overlap, best_index = max(
                ((self.calculate_iou(detection["bbox"], existing["bbox"]), index)
                 for index, existing in enumerate(selected)),
                default=(0., -1),
            )
            evidence = {key: detection[key] for key in ("class_id", "class_name", "confidence")}
            if overlap < self.iou_threshold:
                selected.append(dict(detection, class_evidence=[evidence]))
            elif overlap >= max(.80, self.iou_threshold):
                # Les classes en désaccord restent visibles pour la piste.
                # La boîte et sa confiance restent celles de la sélection d'origine.
                selected[best_index]["class_evidence"].append(evidence)

        return selected

    # ==========================================
    # DETECTION CIBLEE
    # ==========================================

    def detect(self, frame, global_result):

        start = perf_counter()

        height, width = frame.shape[:2]

        extra_detections = []

        for roi in self.rois:

            x1, y1, x2, y2 = roi

            if not (
                0 <= x1 < x2 <= width
                and 0 <= y1 < y2 <= height
            ):
                raise ValueError(
                    f"ROI de detection invalide : {roi}"
                )

            crop = frame[y1:y2, x1:x2].copy()

            # Reutilisation du modele YOLO de M2
            prediction = self.detector.model.predict(
                crop,
                conf=self.confidence,
                classes=self.detector.class_ids,
                device=self.detector.device,
                imgsz=self.image_size,
                verbose=False
            )[0]

            if prediction.boxes is None:
                continue

            boxes = prediction.boxes.cpu()

            for bbox, conf, cls in zip(
                boxes.xyxy.tolist(),
                boxes.conf.tolist(),
                boxes.cls.tolist()
            ):

                bx1, by1, bx2, by2 = bbox

                # Retour aux coordonnees originales
                source_box = [
                    max(x1, min(x2, bx1 + x1)),
                    max(y1, min(y2, by1 + y1)),
                    max(x1, min(x2, bx2 + x1)),
                    max(y1, min(y2, by2 + y1))
                ]

                if (
                    source_box[2] <= source_box[0]
                    or source_box[3] <= source_box[1]
                ):
                    continue

                class_id = int(cls)

                extra_detections.append({
                    "class_id": class_id,
                    "class_name": (
                        self.detector.model.names[class_id]
                    ),
                    "confidence": float(conf),
                    "bbox": source_box
                })

        # Fusion M2 global + detection ROI
        global_detections = global_result["detections"]

        merged = self.merge_detections(
            global_detections + extra_detections
        )

        result = global_result.copy()

        result["detections"] = merged

        roi_ms = (perf_counter() - start) * 1000

        result["detection_ms"] = (
            global_result["detection_ms"] + roi_ms
        )

        result["roi_detection_ms"] = roi_ms

        result["global_detection_count"] = len(
            global_detections
        )

        result["roi_detection_count"] = len(
            extra_detections
        )

        return result
