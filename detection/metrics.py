"""Comptage exploratoire à un seuil IoU fixe, pas un calcul de mAP."""


def area(box):
    return max(0., box[2]-box[0]) * max(0., box[3]-box[1])


def intersection(a, b):
    return max(0., min(a[2], b[2])-max(a[0], b[0])) * max(0., min(a[3], b[3])-max(a[1], b[1]))


def iou(a, b):
    overlap = intersection(a, b)
    union = area(a)+area(b)-overlap
    return overlap/union if union else 0.


def compare(reference, predictions, threshold=.5):
    """Associe par confiance décroissante, même classe, une boîte par véhicule.

    Les prédictions non associées sont exclues si au moins 50 % de leur surface
    recouvre une région ignore. Les erreurs de classe sur un objet annoté ne
    sont jamais cachées par une région ignore voisine.
    """
    truth = [b for b in reference if not b.get('ignore', False)]
    ignores = [b['bbox'] for b in reference if b.get('ignore', False)]
    used = set()
    matches, false_positives, ignored = [], [], []
    for index in sorted(range(len(predictions)), key=lambda j: predictions[j]['confidence'], reverse=True):
        pred = predictions[index]
        eligible = [(iou(pred['bbox'], b['bbox']), j) for j, b in enumerate(truth)
                    if j not in used and b['class_name'] == pred['class_name']]
        score, target = max(eligible, default=(0., -1))
        if target >= 0 and score >= threshold:
            used.add(target)
            matches.append({'prediction': index, 'reference': target, 'iou': score,
                            'class_name': pred['class_name']})
        elif (not any(iou(pred['bbox'], b['bbox']) >= threshold for b in truth)
              and any(intersection(pred['bbox'], zone)/max(area(pred['bbox']), 1e-9) >= .5
                      for zone in ignores)):
            ignored.append(index)
        else:
            false_positives.append(index)
    missed = [j for j in range(len(truth)) if j not in used]
    return dict(tp=len(matches), fp=len(false_positives), fn=len(missed),
                ignored=len(ignored), matches=matches,
                false_positive_indices=false_positives, missed_reference_indices=missed,
                ignored_prediction_indices=ignored)


def summarize(counts):
    tp, fp, fn = (sum(c[k] for c in counts) for k in ('tp', 'fp', 'fn'))
    return dict(tp=tp, fp=fp, fn=fn,
                precision=tp/(tp+fp) if tp+fp else None,
                recall=tp/(tp+fn) if tp+fn else None,
                f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None,
                ignored=sum(c['ignored'] for c in counts))
