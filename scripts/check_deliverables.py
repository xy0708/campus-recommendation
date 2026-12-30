"""核对报告和答辩材料中引用的实验结果，仅读取本地文件。"""
import json
import statistics
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / 'reports/experiments'
OUT = ROOT / 'deliverables'


def read(name):
    return json.loads((EXP / (name + '.json')).read_text(encoding='utf-8'))


def check(actual, expected, label):
    if actual != expected:
        raise ValueError(f'核对失败：{label}')


def check_chart(deck, number, rows, keys, labels):
    path = f'ppt/charts/chart{number}.xml'
    series = ElementTree.fromstring(deck.read(path)).findall('.//{*}ser')
    check(len(series), len(keys), path)
    for node, key in zip(series, keys):
        cats = [v.text for v in node.findall('./{*}cat//{*}v')]
        values = [float(v.text) for v in node.findall('./{*}val//{*}v')]
        check(cats, labels, path + ' labels')
        check(values, [r[key] for r in rows], path + ' ' + key)


def main():
    data = json.loads((OUT / '汇报数据.json').read_text(encoding='utf-8'))
    for key, name in [('classification', 'supervised_final'), ('clustering', 'kmeans_final'),
                      ('recommendation', 'recommend_final')]:
        check(data[key], read(name), name)
    for key, name, skip in [('llm', 'llm_evaluation', 'predictions'),
                            ('http', 'http_performance', 'raw_ms')]:
        rows = read(name)['results']
        check(data[key], [{k: v for k, v in r.items() if k != skip} for r in rows], name)
    stable = read('stability_recommendation')['results']
    summary = []
    for model in ['itemknn', 'mf_no_social', 'social_fixed', 'social_no_edges', 'combined']:
        rows = [r for r in stable if r['model'] == model]
        summary.append([model] + [format(statistics.mean(r[k] for r in rows), '.4f')
                                  for k in ('p10', 'cold_p10')])
    check(data['ablation'], summary, 'ablation')
    rec = data['recommendation']['results']
    with ZipFile(OUT / '实验报告.docx') as doc, ZipFile(OUT / '答辩PPT.pptx') as deck:
        for i, name in enumerate(['logreg_convergence', 'kmeans_convergence', 'recommend_comparison'], 1):
            check(doc.read(f'word/media/image{i}.png'), (EXP / (name + '.png')).read_bytes(), name)
        check(deck.read('ppt/media/image-4-1.png'), doc.read('word/media/image1.png'), 'PPT curve')
        check_chart(deck, 1, rec, ['p10', 'cold_p10'], [r['model'].replace('socialmf_', '') for r in rec])
        check_chart(deck, 2, data['llm'], ['accuracy'], [r['name'] for r in data['llm']])
        check_chart(deck, 3, data['http'], ['p50_ms', 'p95_ms'], ['优化前', '优化后'])
        report = ''.join(ElementTree.fromstring(doc.read('word/document.xml')).itertext())
        slide = ''.join(ElementTree.fromstring(deck.read('ppt/slides/slide4.xml')).itertext())
        for metric in [data['classification']['test']['logreg']['macro_f1'], data['clustering']['selected']['mean']]:
            for text in [report, slide]:
                check(format(metric, '.4f') in text, True, 'F1 / silhouette')
    print('核对通过：汇报数据、报告插图、PPT 曲线与图表、F1 和轮廓系数')


if __name__ == '__main__':
    main()
