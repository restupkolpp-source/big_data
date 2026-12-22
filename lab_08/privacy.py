import itertools
import re
import numpy as np
import pandas as pd
from faker import Faker
from natasha import Doc, Segmenter, NewsEmbedding, NewsNERTagger
from presidio_analyzer import Pattern, PatternRecognizer
from pycanon.anonymity import k_anonymity
from cohort import SEED, WORK, mock

RULES = {
    'ФИО': r'\b[А-ЯЁ][а-яё]+ [А-ЯЁ][а-яё]+ [А-ЯЁ][а-яё]+\b',
    'Адрес': r'ул\. [А-ЯЁа-яё -]+, д\. \d+',
    'Телефон': r'\+7 \(\d{3}\) \d{3}-\d\d-\d\d',
    'СНИЛС': r'\b\d{3}-\d{3}-\d{3} \d{2}\b',
    'ИНН': r'(?<!\d)(?:\d{10}|\d{12})(?!\d)',
    'ОГРН': r'(?<!\d)\d{13}(?!\d)',
    'Паспорт': r'\b\d\d \d\d \d{6}\b'
}


def pii():
    fake = Faker('ru_RU')
    fake.seed_instance(SEED)
    values = []
    for i in range(40):
        values.extend([fake.name_male(), f'ул. {fake.last_name_male()}а, д. {i+1}',
                       fake.numerify('+7 (000) ###-##-##'), fake.numerify('###-###-### ##'),
                       fake.numerify('00##########'), fake.numerify('00###########'),
                       fake.numerify('00 00 ######')])
    truth = list(RULES)*40 + ['нет']*80
    notes = ['Контакт: '+s for s in values] + ['Повторная запись № '+str(i) for i in range(80)]
    recognizers = {key:PatternRecognizer(supported_entity=key, supported_language='ru',
                   patterns=[Pattern(key,regex,.85)], global_regex_flags=re.UNICODE)
                   for key,regex in RULES.items()}
    segmenter, ner = Segmenter(), NewsNERTagger(NewsEmbedding())
    raw = mock().iloc[:12000].copy()
    raw['note'] = ''
    raw.loc[:len(notes)-1,'note'] = notes
    predictions, masked = [], []
    for text in raw.loc[raw.note != '', 'note']:
        doc = Doc(text)
        doc.segment(segmenter)
        doc.tag_ner(ner)
        found = {name for name, detector in recognizers.items()
                 if detector.analyze(text, entities=[name])}
        found.update({'PER':'ФИО','LOC':'Адрес'}[s.type] for s in doc.spans if s.type in ('PER','LOC'))
        predictions.append(found)
        # Для неструктурированной ячейки заменяю весь текст, включая границы сущности.
        masked.append('[удалено]' if found else text)
    rows = []
    for name in RULES:
        actual = np.array([s == name for s in truth])
        detected = np.array([name in s for s in predictions])
        tp, fp, fn = (actual & detected).sum(), (~actual & detected).sum(), (actual & ~detected).sum()
        rows.append([name, int(actual.sum()), fp, fn, tp/max(tp+fp,1), tp/(tp+fn)])
    report = pd.DataFrame(rows,columns=['Тип','Внедрено','FP','FN','Precision','Recall'])
    report.to_csv(WORK/'pii.csv',index=False)
    raw.loc[:len(masked)-1,'note'] = masked
    assert not any(v in '\n'.join(raw.note) for v in values)
    print('Ложные метки ФИО по исходным типам',
          pd.Series([t for t,f in zip(truth,predictions) if t!='ФИО' and 'ФИО' in f]).value_counts().to_dict())
    print(report)
    return values


def anonymity(data):
    raw = data[['age','district','month','sex']].copy()
    counts = raw.value_counts()
    print('Единичный профиль',tuple(map(int,counts[counts==1].index[0])),list(raw.columns))
    rows = []
    for a,d,m in itertools.product([1,2,3,6,9,18,36,72], [1,2,5,10,15,30], [1,2,3,4,6,12]):
        group = raw.assign(age=(raw.age-18)//a, district=raw.district//d, month=(raw.month-1)//m)
        sizes = group.value_counts()
        loss = ((a-1)/71+(d-1)/29+(m-1)/11)/4
        rows.append([a,d,m,sizes.min(),(sizes<=2).sum(),(sizes==1).sum(),loss])
    grid = pd.DataFrame(rows,columns=['age','district','month','k_min','rare','singles','loss'])
    best = []
    for k in (1,2,5,10):
        row = grid[grid.k_min >= k].sort_values(['loss','age','district']).iloc[0].copy()
        grouped = raw.assign(age=(raw.age-18)//int(row.age), district=raw.district//int(row.district),
                             month=(raw.month-1)//int(row.month))
        assert k_anonymity(grouped, list(raw.columns)) == row.k_min
        row['requested'] = k
        best.append(row)
    result = pd.DataFrame(best).set_index('requested')
    result.to_csv(WORK/'k.csv')
    print(result)
    return grid, result


if __name__ == '__main__':
    pii()
    anonymity(mock().iloc[:12000])
