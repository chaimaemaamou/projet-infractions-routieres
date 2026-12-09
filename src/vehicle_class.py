"""Type du véhicule déduit des observations récentes d'une piste."""

from collections import Counter, deque


class VehicleClass:
    WINDOW = 12
    MIN_OBSERVATIONS = 5
    MIN_AGREEMENT = 2 / 3
    MIN_MEAN_CONFIDENCE = .25

    def __init__(self):
        self.frames = deque(maxlen=self.WINDOW)
        self.confirmed = None
        self.challenger = None
        self.challenger_frames = 0

    def observe(self, detection):
        # Plusieurs boîtes peuvent décrire le même objet dans l'image.
        # Compter la meilleure prédiction de chaque classe, puis borner le poids
        # total de l'image à la meilleure confiance.
        observations = {}
        for evidence in detection.get("class_evidence") or [detection]:
            key = evidence["class_id"], evidence["class_name"]
            observations[key] = max(observations.get(key, 0.), evidence["confidence"])
        self.frames.append(observations)

        scores, supporting_frames, raw_totals = Counter(), Counter(), Counter()
        for observations in self.frames:
            combined = sum(observations.values())
            if not combined:
                continue
            strongest = max(observations.values())
            leaders = [key for key, score in observations.items() if score == strongest]
            if len(leaders) == 1:
                supporting_frames[leaders[0]] += 1
            for key, score in observations.items():
                scores[key] += score / combined * strongest
                raw_totals[key] += score

        if scores:
            leader, score = scores.most_common(1)[0]
            total = sum(scores.values())
            agreement = score / total
            mean_confidence = raw_totals[leader] / sum(leader in frame for frame in self.frames)
            qualifies = (supporting_frames[leader] >= self.MIN_OBSERVATIONS
                         and agreement >= self.MIN_AGREEMENT
                         and mean_confidence >= self.MIN_MEAN_CONFIDENCE)
            self.confirm(leader if qualifies else None)
            if self.confirmed is not None and scores[self.confirmed] / total >= .5:
                class_id, class_name = self.confirmed
                count = sum(self.confirmed in frame for frame in self.frames)
                confidence = raw_totals[self.confirmed] / count
                if confidence >= self.MIN_MEAN_CONFIDENCE:
                    return dict(class_id=class_id, class_name=class_name, class_status="confirmed",
                                class_agreement=scores[self.confirmed] / total,
                                class_confidence=confidence)
        else:
            agreement = 0.
            self.confirm(None)

        status = "pending" if len(self.frames) < self.MIN_OBSERVATIONS else "uncertain"
        return dict(class_id=None, class_name="unknown", class_status=status,
                    class_agreement=agreement, class_confidence=None)

    def confirm(self, candidate):
        if candidate is None or candidate == self.confirmed:
            self.challenger = None
            self.challenger_frames = 0
        elif self.confirmed is None:
            self.confirmed = candidate
        else:
            self.challenger_frames = self.challenger_frames + 1 if candidate == self.challenger else 1
            self.challenger = candidate
            if self.challenger_frames >= self.MIN_OBSERVATIONS:
                self.confirmed = candidate
                self.challenger = None
                self.challenger_frames = 0
