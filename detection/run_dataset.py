"""Choisir automatiquement les configurations M2 d'une vidéo du dataset."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys

from detection.lanes import LaneMap, source_digest
from detection.scene import SceneAnalyzer

ROOT = Path(__file__).resolve().parents[1]


def load_catalog(path):
    catalog = json.loads(Path(path).read_text())
    if catalog.get('schema_version') != 'dataset-config-1.0':
        raise ValueError('Version de catalogue non reconnue')
    entries = catalog.get('videos', [])
    ids = set()
    for entry in entries:
        key = entry['video_id']
        if key in ids:
            raise ValueError('Vidéo dupliquée : '+key)
        ids.add(key)
        if not entry.get('lanes') and entry.get('status') != 'unavailable':
            raise ValueError('Une configuration absente doit être signalée unavailable')
    return entries


def verify_entry(entry):
    source = ROOT / entry['source']
    if source_digest(source) != entry['source_sha256']:
        raise ValueError('Vidéo modifiée : reconfigurer '+entry['video_id'])
    lanes = LaneMap.from_file(ROOT / entry['lanes']) if entry.get('lanes') else None
    scene = SceneAnalyzer.from_file(ROOT / entry['scene']) if entry.get('scene') else None
    for item in (lanes, scene):
        if item:
            item.verify_source(source)
            if item.config['camera_id'] != entry['camera_id']:
                raise ValueError('Caméra incohérente dans le catalogue')
    if lanes and scene:
        if lanes.config['image_size'] != scene.config['image_size']:
            raise ValueError('Dimensions incohérentes')
        ids = {lane['lane_id'] for lane in lanes.config['lanes']}
        if any(lane['lane_id'] not in ids for lane in scene.config['lanes']):
            raise ValueError('Le feu référence une voie absente')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--video', default='all', help='all ou identifiant (ex. wrong_way_01)')
    parser.add_argument('--list', action='store_true', help='Afficher les vidéos et leurs limites')
    parser.add_argument('--limit', type=int, default=0, help='Images par vidéo ; 0 = vidéo entière')
    parser.add_argument('--no-display', action='store_true')
    parser.add_argument('--output-dir', help='Nouveau dossier de résultats')
    args = parser.parse_args()
    if args.limit < 0:
        parser.error('--limit doit être positif ou nul')
    entries = load_catalog(ROOT / 'configs/videos/index.json')
    if args.list:
        for entry in entries:
            print(entry['video_id']+' : '+entry['notes'])
        return
    selected = entries if args.video == 'all' else [e for e in entries if e['video_id'] == args.video]
    if not selected:
        parser.error('Vidéo inconnue ; utiliser --list')
    # Vérifier toutes les sources avant de lancer des calculs et créer des résultats.
    for entry in selected:
        verify_entry(entry)
    out = Path(args.output_dir).resolve() if args.output_dir else ROOT / 'output/m2' / datetime.now().strftime('dataset-%Y%m%d-%H%M%S-%f')
    if out.exists():
        parser.error('Le dossier de sortie existe déjà ; choisir un nouveau dossier')
    out.mkdir(parents=True)
    report = dict(configuration_catalog='configs/videos/index.json', videos=[])
    failed = False
    for entry in selected:
        name = entry['video_id']
        print('\n'+name+' : '+entry['notes'], flush=True)
        cmd = [sys.executable, '-m', 'detection.run', '--source', entry['source'],
               '--camera-id', entry['camera_id'], '--limit', str(args.limit),
               '--output', str(out/(name+'.jsonl')), '--preview', str(out/(name+'.jpg'))]
        for option in ('lanes', 'scene'):
            if entry.get(option):
                cmd += ['--'+option, entry[option]]
        if args.no_display:
            cmd.append('--no-display')
        result = subprocess.run(cmd, cwd=ROOT)
        failed |= result.returncode != 0
        record = dict(video_id=name, configuration_status=entry['status'], notes=entry['notes'],
                      lanes=entry.get('lanes'), scene=entry.get('scene'), returncode=result.returncode)
        if result.returncode == 0:
            with (out/(name+'.jsonl')).open() as stream:
                record['frames_processed'] = sum(1 for _ in stream)
        report['videos'].append(record)
        (out/'rapport.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print('\nRésultats et rapport :', out)
    if failed:
        parser.exit(1, 'Au moins une vidéo a échoué ; consulter le rapport.\n')


if __name__ == '__main__':
    main()
