"""Read-only catalogue of the original technical Markdown files (no SDL dependency)."""
from dataclasses import dataclass
from pathlib import Path
import re
import unicodedata
from functools import cached_property

GROUPS = {'06':'Modelo físico','07':'Campo eléctrico','08':'Ionización',
          '09':'Medición','10':'Análisis y cuaderno'}
ROW = re.compile(r'^\|\s*(\d{2}\.\w+)\s*\|\s*\[([^]]+)\]\(([^)]+)\)\s*\|\s*([^|]+)\|',re.M)


def normalized(text):
    return ''.join(c for c in unicodedata.normalize('NFD',text.casefold()) if not unicodedata.combining(c))


@dataclass(frozen=True)
class Article:
    id: str
    title: str
    filename: str
    status: str
    body: str

    @property
    def group(self): return self.id[:2]

    @cached_property
    def search_text(self): return normalized(' '.join((self.id,self.title,self.body)))


def load(root):
    root=Path(root).resolve()
    index=(root/'README.md').read_text(encoding='utf-8-sig')
    articles=[]; seen=set()
    for key,title,filename,status in ROW.findall(index):
        path=(root/filename).resolve()
        if path.parent!=root or path.suffix!='.md' or key in seen: continue
        articles.append(Article(key,title,filename,status.strip(),path.read_text(encoding='utf-8-sig')))
        seen.add(key)
    if not articles: raise ValueError('El índice no contiene fichas técnicas.')
    return tuple(articles)


def blocks(body):
    """Preserve every content line; fences select typography, not evaluation."""
    code=False; math=False
    for line in body.splitlines():
        if line.startswith('```'):
            code=not code
            if code: yield 'note',line[3:].strip() or 'Código'
            continue
        if not code and line.strip() in (r'\[',r'\]', '$$'):
            math=not math; continue
        if code or math: yield 'code',line
        elif not line.strip(): yield 'space',''
        elif line.startswith('#'): yield 'heading',line.lstrip('#').strip()
        elif line.startswith('|'): yield 'code',line
        else: yield 'text',line


class Reader:
    def __init__(self,root):
        self.articles=();self.error=None
        try:self.articles=load(root)
        except (OSError,UnicodeError,ValueError) as exc:self.error=str(exc)
        self.group='06';self.query='';self.index_page=0;self.page=0
        self.search_focused=False;self.caret=0
        self.match_index=None;self.match_request=None
        self.selected=self.articles[0] if self.articles else None

    def results(self):
        words=normalized(self.query).split()
        if words:return tuple(a for a in self.articles if all(w in a.search_text for w in words))
        return tuple(a for a in self.articles if a.group==self.group)

    def change_group(self,group):
        if group not in GROUPS:return
        self.group=group;self.query='';self.index_page=0
        rows=self.results();self.selected=rows[0] if rows else None;self.page=0
        self.match_index=None;self.match_request=None

    def search(self,query,preserve=False):
        self.query=query[:100];self.index_page=0;self.caret=len(self.query)
        self.match_index=None;self.match_request=None
        if not preserve:
            self.page=0;rows=self.results();self.selected=rows[0] if rows else None

    def confirm_search(self):
        self.focus_search(False)
        if not self.query.strip():return
        rows=self.results()
        if self.selected not in rows:self.selected=rows[0] if rows else None;self.page=0
        if self.selected in rows:
            self.index_page=rows.index(self.selected)//7
            self.match_request='first'

    def request_match(self,delta):
        if not self.query.strip():return
        self.focus_search(False)
        if self.selected not in self.results():
            self.confirm_search();return
        self.match_request=delta

    def resolve_matches(self,hits):
        request=self.match_request;self.match_request=None
        if not hits:
            self.match_index=None
            if request=='first':self.page=0
            return
        if self.match_index is not None and self.match_index>=len(hits):self.match_index=None
        if request=='first':self.match_index=0
        elif request in (-1,1):
            if self.match_index is not None:self.match_index=(self.match_index+request)%len(hits)
            elif request==1:self.match_index=next((i for i,h in enumerate(hits) if h.page>=self.page),0)
            else:self.match_index=next((i for i in range(len(hits)-1,-1,-1) if hits[i].page<=self.page),len(hits)-1)
        if request is not None and self.match_index is not None:self.page=hits[self.match_index].page

    def focus_search(self,focused=True):
        self.search_focused=focused
        if focused:self.caret=len(self.query)

    def edit(self,action,text=''):
        if not self.search_focused:return
        q=self.query;p=max(0,min(self.caret,len(q)))
        if action=='left':self.caret=max(0,p-1);return
        if action=='right':self.caret=min(len(q),p+1);return
        if action=='home':self.caret=0;return
        if action=='end':self.caret=len(q);return
        if action=='backspace' and p:q=q[:p-1]+q[p:];p-=1
        elif action=='delete':q=q[:p]+q[p+1:]
        elif action=='insert':
            text=''.join(c for c in text if c.isprintable())[:max(0,100-len(q))]
            q=q[:p]+text+q[p:];p+=len(text)
        else:return
        if q!=self.query:self.search(q,preserve=True)
        self.caret=p

    def select(self,key):
        article=next((a for a in self.results() if a.id==key),None)
        if article:
            self.selected=article;self.page=0;self.match_index=None
            self.match_request='first' if self.query.strip() else None

    def move_index(self,delta):
        self.index_page=max(0,min(self.index_page+delta,max(0,(len(self.results())-1)//7)))

    def move(self,delta):
        self.page=max(0,self.page+delta);self.match_index=None;self.match_request=None

# Presentation tokens are separate from the immutable original documents.
INLINE=re.compile(r'(`[^`\n]+`|\*\*[^*\n]+\*\*|\*[^*\n]+\*|\[[^\]\n]+\]\([^\n)]+\))')

def spans(line):
    for part in INLINE.split(line):
        if not part:continue
        if part.startswith('`') and part.endswith('`'):yield 'mono',part[1:-1]
        elif part.startswith('**') and part.endswith('**'):yield 'bold',part[2:-2]
        elif part.startswith('*') and part.endswith('*'):yield 'serif',part[1:-1]
        elif re.fullmatch(r'\[[^]]+\]\([^)]+\)',part):yield 'sans',part[1:part.index(']')]
        else:yield 'sans',part


def rich_blocks(body):
    lines=body.splitlines();i=0;first=True
    while i<len(lines):
        line=lines[i];s=line.strip();i+=1
        if first and s.startswith('# '):first=False;continue
        if s:first=False
        if s.startswith('```'):
            yield 'note',s[3:].strip() or 'Código'
            while i<len(lines) and not lines[i].strip().startswith('```'):
                yield 'code',lines[i];i+=1
            if i<len(lines):i+=1
        elif s.startswith(r'\[') or s.startswith('$$'):
            start,end=(r'\[',r'\]') if s.startswith(r'\[') else ('$$','$$')
            math=s[len(start):]
            while end not in math and i<len(lines):math+='\n'+lines[i];i+=1
            if end in math:
                value,tail=math.split(end,1);yield 'math',value.strip()
                if tail.strip():yield 'text',tail.strip()
            else:yield 'code',start+math
        elif s.startswith('|'):
            rows=[s]
            while i<len(lines) and lines[i].strip().startswith('|'):rows.append(lines[i].strip());i+=1
            cells=[tuple(c.strip() for c in row.strip('|').split('|')) for row in rows]
            if len(cells)>1 and all(re.fullmatch(r':?-{3,}:?',c) for c in cells[1]) and all(len(row)==len(cells[0]) for row in cells):
                yield 'table',(cells[0],*cells[2:])
            else:
                for row in rows:yield 'text',row
        elif not s:yield 'space',''
        elif s.startswith('#'):yield 'heading',s.lstrip('#').strip()
        elif s in ('---','***','___'):yield 'rule',''
        elif s.startswith(('- ','* ')):yield 'text','• '+s[2:]
        elif s.startswith('> '):yield 'note',s[2:]
        else:yield 'text',line.rstrip()
