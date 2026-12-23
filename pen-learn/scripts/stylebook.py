"""Check and activate an agent's observations, or look up analogies without mutating them."""
import argparse
import json
import os
from pathlib import Path
import re
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'references' / 'v5.json'
HOME = Path(os.environ.get('PEN_STYLE_HOME') or Path.home() / '.pen-board')
LIVE = HOME / 'style.json'
OLD = HOME / 'previous.json'
SHAPES = {'独体','左右','上下','包围','左中右','上中下'}
POS = re.compile(r'([左右上下内外中]{1,2})(.)$')


def short(s, maximum):
    return isinstance(s, str) and s.isprintable() and bool(s.strip()) and len(s) <= maximum


def check(data):
    keys = {'version','observed','habits','cues'}
    if not isinstance(data, dict) or set(data) != keys or data['version'] != 1:
        raise ValueError('需要 version=1 和 observed、habits、cues 三项')
    if not short(data['observed'], 256):
        raise ValueError('observed 只列能辨认的单字或符号')
    seen = set(data['observed'])
    for k in ('habits','cues'):
        if not isinstance(data[k], list) or not 1 <= len(data[k]) <= (8 if k=='habits' else 64):
            raise ValueError('请检查规则数量 '+k)
    for row in data['habits']:
        if not isinstance(row,list) or len(row)!=2 or not short(row[0],16) or not short(row[1],90):
            raise ValueError('habits 每条填依据字和习惯')
        proof=set(row[0])
        if not proof <= seen or len({v for v in proof if v.isalnum()})<2:
            raise ValueError('全局习惯需要至少两个不同的已观察字作依据')
    for row in data['cues']:
        if (not isinstance(row,list) or len(row) not in (3,4) or not short(row[0],10)
                or not short(row[1],1) or row[1] not in seen or not short(row[2],90)):
            raise ValueError('局部线索需要标签、已观察的例字和说明')
        if len(row)==4:
            if not short(row[3],180):
                raise ValueError('轨迹片段过长')
            for part in re.split(r'[/~]',row[3]):
                pts=part.strip().lstrip('!').split()
                if not pts or len(pts)%2 or not all(re.fullmatch(r'-?(?:\d+(?:\.\d+)?|\.\d+)(?:@\d*\.\d+)?',p) for p in pts):
                    raise ValueError('轨迹必须是成对的局部坐标')
    return data


def load(path):
    return check(json.loads(path.read_text(encoding='utf-8-sig')))


def replace(path, data):
    HOME.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile('w',dir=HOME,delete=False,encoding='utf-8') as f:
        json.dump(data,f,ensure_ascii=False,indent=2)
    try:
        os.replace(f.name,path)
    finally:
        Path(f.name).unlink(missing_ok=True)


def commit(draft):
    data=load(draft)
    if LIVE.exists():
        prev=load(LIVE)
        if data==prev:
            return
        replace(OLD,prev)
    replace(LIVE,data)


def match(tag,key):
    if tag==key:
        return 3
    a,b=POS.fullmatch(tag),POS.fullmatch(key)
    if a and b and tag not in SHAPES and key not in SHAPES and a[2]==b[2]:
        return 2
    return 0


def hints(book,requests,strokes=False):
    for proof,rule in book['habits']:
        yield f'· {rule}〔{proof}〕'
    sent=set()
    for request in dict.fromkeys(requests):
        target,_,raw=request.partition('=')
        if len(target)!=1:
            raise ValueError('每个目标单独一项，例如 星=上下,上日,下生 件=左右,左亻,右牛')
        tags=list(dict.fromkeys(filter(None,re.split('[,，]',raw))))
        if target in book['observed']:
            yield f'{target} 为已观察字，不能当生字评估。'
        results=[]
        for tag in sorted(tags,key=lambda t:t in SHAPES):
            ranked=[(match(tag,c[0]),-i,c) for i,c in enumerate(book['cues']) if c[1]!=target]
            score,_,cue=max(ranked,default=(0,0,None))
            if not score:
                continue
            key,ch,note,*snippet=cue
            if score==2:
                note+=' 换位参考，只借运笔，按新位置重排。'
            if strokes and snippet and key not in sent:
                note+=' 原局部轨迹 '+snippet[0]
                sent.add(key)
            results.append(f'{tag} ← {ch}·{key}　{note}')
            if len(results)==3:
                break
        yield target+'　'+(' / '.join(results) or '仅用共性，按正确结构自由写。')


def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest='action',required=True)
    h=sub.add_parser('hint')
    h.add_argument('targets',nargs='*')
    h.add_argument('--draft',type=Path)
    h.add_argument('--strokes',action='store_true')
    for op in ('check','save'):
        sub.add_parser(op).add_argument('file',type=Path)
    sub.add_parser('undo')
    a=p.parse_args()
    if a.action=='hint':
        src=a.draft or (LIVE if LIVE.exists() else BASE)
        print('V5 初版仿写参考' if src==BASE else ('试读草稿' if a.draft else '当前个人笔迹'))
        print(*hints(load(src),a.targets,a.strokes),sep='\n')
    elif a.action=='check':
        d=load(a.file)
        print(len(set(d['observed'])),'个观察字或符号，',len(d['habits']),'条共性，',len(d['cues']),'条线索')
    elif a.action=='save':
        commit(a.file)
        print(LIVE)
    elif OLD.exists():
        load(OLD)
        os.replace(OLD,LIVE)
        print('已恢复上一份个人笔迹')
    elif LIVE.exists():
        LIVE.unlink()
        print('已恢复 V5 仿写参考')
    else:
        print('已在使用 V5 仿写参考')


if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError) as e:
        raise SystemExit(str(e))
