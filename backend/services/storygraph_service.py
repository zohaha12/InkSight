"""
StoryGraph Service - Chapter Concept Map
Dissertation: NER + Relationship Extraction for educational concept mapping
CS/Academic textbooks — chapter-level study graphs
"""
import re, time
from typing import List, Dict, Optional
from collections import defaultdict, Counter


class StoryGraphService:

    def __init__(self):
        self.stop_words = {
            'the','a','an','and','or','but','in','on','at','to','for','of',
            'with','by','from','up','about','into','through','during','before',
            'after','above','below','between','each','few','more','most','other',
            'some','such','than','too','very','just','this','that','these','those',
            'is','are','was','were','be','been','being','have','has','had','do',
            'does','did','will','would','could','should','may','might','must',
            'can','shall','not','no','nor','so','yet','both','either','neither',
            'one','two','three','also','then','when','where','who','which','what',
            'how','why','all','any','its','his','her','their','our','your','my',
            'we','they','he','she','it','i','you','chapter','section','page',
            'figure','table','example','note','see','using','used','use','first',
            'second','third','new','old','same','different','however','therefore',
            'thus','hence','since','because','following','given','consider',
        }

        self.rel_verbs = {
            'uses':       ['uses','utilizes','employs','applies','relies on','based on','built on'],
            'extends':    ['extends','inherits','derives from','is a subclass of','is a type of','generalizes'],
            'implements': ['implements','realizes','provides','defines','specifies'],
            'contains':   ['contains','includes','has','holds','stores','consists of','composed of'],
            'calls':      ['calls','invokes','executes','triggers','runs'],
            'improves':   ['improves','optimizes','replaces','supersedes','overcomes'],
            'contrasts':  ['versus','vs','compared to','unlike','whereas','in contrast'],
            'requires':   ['requires','needs','depends on','assumes'],
        }

        self.cs_concepts = {
            'bubble sort','insertion sort','selection sort','merge sort','quick sort',
            'heap sort','radix sort','counting sort','bucket sort','shell sort',
            'binary search','linear search','depth-first search','breadth-first search',
            'dfs','bfs','a* search','heuristic search',
            'linked list','doubly linked list','circular linked list',
            'stack','queue','deque','priority queue',
            'binary tree','binary search tree','avl tree','red-black tree','b-tree',
            'heap','min heap','max heap',
            'hash table','hash map','hash function','open addressing','separate chaining',
            'graph','directed graph','undirected graph','weighted graph',
            'array','dynamic array','sparse array','matrix',
            'trie','suffix tree','segment tree',
            'dynamic programming','greedy algorithm','divide and conquer',
            'backtracking','branch and bound','memoization','tabulation',
            'dijkstra','bellman-ford','floyd-warshall','prim','kruskal',
            'topological sort','strongly connected components',
            'time complexity','space complexity','big-o notation','asymptotic analysis',
            'best case','worst case','average case','amortized analysis',
            'object-oriented programming','encapsulation','inheritance','polymorphism',
            'abstraction','interface','abstract class','design pattern',
            'factory method','singleton','observer','decorator','strategy','adapter',
            'functional programming','procedural programming','declarative programming',
            'recursion','iteration','higher-order function','lambda','closure',
            'operating system','process','thread','deadlock','mutex','semaphore',
            'virtual memory','paging','cache','pipeline',
            'tcp/ip','http','rest','api','socket','protocol',
            'java','python','c++','javascript','kotlin','swift','rust',
            'compiler','interpreter','garbage collection',
            'static typing','dynamic typing','type inference',
            'relational database','sql','nosql','normalization','transaction',
            'machine learning','neural network','deep learning','gradient descent',
            'natural language processing','classification','regression','clustering',
        }

        self.cache: Dict = {}

    # ── Public API ────────────────────────────────────────────────────────────

    def generate_storygraph(self, text: str, book_id: str = '',
                            chapter_number=None, max_entities: int = 20) -> Dict:
        start = time.time()
        cache_key = f'{book_id}_{chapter_number}_{hash(text[:400])}'
        if cache_key in self.cache:
            return self.cache[cache_key]

        clean = self._clean_text(text)
        entities = self._extract_entities(clean, max_entities)
        relationships = self._extract_relationships(clean, entities)
        nodes = self._build_nodes(entities)
        edges = self._build_edges(relationships, entities)
        nodes = self._compute_centrality(nodes, edges)

        result = {
            'nodes': nodes,
            'edges': edges,
            'entity_count': len(nodes),
            'relationship_count': len(edges),
            'processing_time': round(time.time() - start, 2),
            'entity_types': self._count_types(nodes),
            'most_connected': self._top_nodes(nodes, edges, 5),
            'chapter_summary': self._chapter_summary(nodes, edges),
        }
        self.cache[cache_key] = result
        return result

    def generate_for_chapter(self, book_id: str, chapter_number: int,
                              max_entities: int = 25) -> Dict:
        from services.book_service import book_service
        chapter_data = book_service.get_chapter_pages(book_id, chapter_number)
        if not chapter_data:
            return {'error': 'Chapter not found'}
        all_text = '\n\n'.join(
            p['content'] for p in chapter_data['pages'] if p.get('content')
        )
        if len(all_text) < 100:
            return {'error': 'Insufficient content in chapter'}
        result = self.generate_storygraph(all_text, book_id, chapter_number, max_entities)
        result.update({
            'book_id': book_id,
            'book_title': chapter_data['book_title'],
            'chapter': chapter_data['chapter'],
            'pages_analysed': len(chapter_data['pages']),
        })
        return result

    def generate_for_page_range(self, book_id: str, start_page: int,
                                end_page: int, max_entities: int = 20) -> Dict:
        from services.book_service import book_service
        book = book_service.get_book(book_id)
        if not book:
            return {'error': 'Book not found'}
        texts = []
        for pn in range(start_page, end_page + 1):
            p = book_service.get_page(book_id, pn)
            if p and p.get('content'):
                texts.append(p['content'])
        if not texts:
            return {'error': 'No content in page range'}
        result = self.generate_storygraph('\n\n'.join(texts), book_id, max_entities=max_entities)
        result.update({'book_id': book_id, 'book_title': book['title'],
                       'page_range': f'{start_page}-{end_page}',
                       'pages_analysed': len(texts)})
        return result

    def generate_for_page(self, book_id: str, page_number: int) -> Dict:
        from services.book_service import book_service
        texts = []
        for pn in [page_number - 1, page_number, page_number + 1]:
            p = book_service.get_page(book_id, pn)
            if p and p.get('content'):
                texts.append(p['content'])
        if not texts:
            return {'error': 'Page not found'}
        result = self.generate_storygraph('\n\n'.join(texts), book_id, max_entities=15)
        result.update({'book_id': book_id, 'page': page_number})
        return result

    def clear_cache(self):
        self.cache.clear()

    # ── Entity Extraction ─────────────────────────────────────────────────────

    def _extract_entities(self, text: str, max_entities: int) -> List[Dict]:
        raw: Dict[str, Dict] = {}
        text_lower = text.lower()

        # 1. Curated CS concepts — highest precision
        for concept in self.cs_concepts:
            count = len(re.findall(r'\b' + re.escape(concept) + r'\b', text_lower))
            if count > 0:
                pos = text_lower.find(concept)
                self._upsert(raw, concept.title(), 'CONCEPT', count, pos, text)

        # 2. Definition patterns
        def_patterns = [
            r'([A-Z][a-zA-Z\s]{3,40}?)\s+(?:is|are)\s+(?:a|an|the)?\s*(?:type of|kind of|method|technique|approach|algorithm|structure|concept)',
            r'(?:called|known as|termed|referred to as)\s+(?:the\s+)?([A-Za-z][a-zA-Z\s]{3,35}?)(?:\.|,|;|\s+which|\s+that)',
            r'(?:define|defines)\s+(?:a|an|the)?\s*([A-Za-z][a-zA-Z\s]{3,35}?)\s+as',
        ]
        for pattern in def_patterns:
            for m in re.finditer(pattern, text, re.IGNORECASE):
                name = m.group(1).strip().rstrip('.,;')
                if self._valid_name(name):
                    count = max(1, text_lower.count(name.lower()))
                    self._upsert(raw, name.title(), 'TERM', count, m.start(), text)

        # 3. Capitalised multi-word phrases mentioned >= 2 times
        cap_pat = r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3})\b'
        for m in re.finditer(cap_pat, text):
            name = m.group(1).strip()
            if self._valid_name(name) and not self._all_stop(name):
                count = len(re.findall(r'\b' + re.escape(name) + r'\b', text))
                if count >= 2:
                    self._upsert(raw, name, 'PERSON', count, m.start(), text)

        priority = {'CONCEPT': 3, 'TERM': 2, 'PERSON': 1}
        scored = sorted(raw.values(),
                        key=lambda e: e['frequency'] * priority.get(e['type'], 1),
                        reverse=True)
        return scored[:max_entities]

    def _upsert(self, raw, name, etype, freq, pos, text):
        key = name.lower().strip()
        if key in self.stop_words or len(key) < 4:
            return
        if key not in raw:
            raw[key] = {'id': self._make_id(name), 'name': name, 'type': etype,
                        'frequency': freq, 'first_pos': pos,
                        'context': self._snippet(text, pos, name)}
        else:
            raw[key]['frequency'] = max(raw[key]['frequency'], freq)
            p = {'CONCEPT': 3, 'TERM': 2, 'PERSON': 1}
            if p.get(etype, 0) > p.get(raw[key]['type'], 0):
                raw[key]['type'] = etype
                raw[key]['name'] = name

    def _valid_name(self, name: str) -> bool:
        words = name.strip().split()
        if not (1 <= len(words) <= 6) or not (4 <= len(name) <= 50):
            return False
        if name.isupper() or re.match(r'^[\d\W]+$', name):
            return False
        return True

    def _all_stop(self, name: str) -> bool:
        return all(w.lower() in self.stop_words for w in name.split())

    # ── Relationship Extraction ───────────────────────────────────────────────

    def _extract_relationships(self, text: str, entities: List[Dict]) -> List[Dict]:
        rels: List[Dict] = []
        seen: set = set()
        sentences = self._sentences(text)

        for i, e1 in enumerate(entities):
            for j, e2 in enumerate(entities):
                if i >= j:
                    continue
                pair = f'{e1["id"]}_{e2["id"]}'
                if pair in seen:
                    continue
                rel = self._match_relation(text, e1['name'], e2['name'])
                if rel:
                    rels.append({'source': e1['id'], 'target': e2['id'],
                                 'type': rel['type'], 'strength': 3,
                                 'label': rel['type'].replace('_', ' '),
                                 'evidence': rel['evidence']})
                    seen.add(pair)

        for sent in sentences:
            sl = sent.lower()
            in_sent = [e for e in entities if e['name'].lower() in sl]
            for i in range(len(in_sent)):
                for j in range(i + 1, len(in_sent)):
                    e1, e2 = in_sent[i], in_sent[j]
                    pair = f'{e1["id"]}_{e2["id"]}'
                    if pair not in seen:
                        rels.append({'source': e1['id'], 'target': e2['id'],
                                     'type': 'related_to', 'strength': 1,
                                     'label': '', 'evidence': sent[:150]})
                        seen.add(pair)

        rels.sort(key=lambda r: r['strength'], reverse=True)
        return rels[:80]

    def _match_relation(self, text: str, name1: str, name2: str):
        e1, e2 = re.escape(name1), re.escape(name2)
        for rtype, verbs_list in self.rel_verbs.items():
            verbs = '|'.join(re.escape(v) for v in verbs_list)
            for n1, n2 in [(e1, e2), (e2, e1)]:
                pat = rf'\b{n1}\b.{{0,80}}(?:{verbs})\b.{{0,80}}\b{n2}\b'
                m = re.search(pat, text, re.IGNORECASE | re.DOTALL)
                if m:
                    return {'type': rtype, 'evidence': text[m.start():m.start()+150]}
        return None

    # ── Graph Construction ────────────────────────────────────────────────────

    def _build_nodes(self, entities: List[Dict]) -> List[Dict]:
        colors = {
            'CONCEPT': {'bg': '#2563EB', 'border': '#1D4ED8', 'text': '#ffffff'},
            'TERM':    {'bg': '#059669', 'border': '#047857', 'text': '#ffffff'},
            'PERSON':  {'bg': '#DC2626', 'border': '#B91C1C', 'text': '#ffffff'},
            'PLACE':   {'bg': '#D97706', 'border': '#B45309', 'text': '#ffffff'},
            'ORG':     {'bg': '#7C3AED', 'border': '#6D28D9', 'text': '#ffffff'},
        }
        shapes = {'CONCEPT': 'box', 'TERM': 'ellipse', 'PERSON': 'circle',
                  'PLACE': 'diamond', 'ORG': 'hexagon'}
        nodes = []
        for e in entities:
            c = colors.get(e['type'], {'bg': '#6B7280', 'border': '#4B5563', 'text': '#fff'})
            size = max(18, min(50, 18 + e['frequency'] * 4))
            nodes.append({'id': e['id'], 'label': e['name'], 'type': e['type'],
                          'frequency': e['frequency'], 'context': e.get('context', ''),
                          'color': c, 'shape': shapes.get(e['type'], 'ellipse'),
                          'size': size, 'degree': 0, 'centrality': 0.0})
        return nodes

    def _build_edges(self, rels: List[Dict], entities: List[Dict]) -> List[Dict]:
        valid_ids = {e['id'] for e in entities}
        edge_colors = {
            'uses': '#3B82F6', 'extends': '#10B981', 'implements': '#8B5CF6',
            'contains': '#F59E0B', 'calls': '#EF4444', 'improves': '#06B6D4',
            'contrasts': '#F97316', 'requires': '#6366F1', 'related_to': '#CBD5E1',
        }
        edges = []
        for r in rels:
            if r['source'] in valid_ids and r['target'] in valid_ids:
                edges.append({
                    'from': r['source'], 'to': r['target'],
                    'type': r['type'], 'label': r.get('label', ''),
                    'color': edge_colors.get(r['type'], '#CBD5E1'),
                    'strength': r['strength'], 'evidence': r.get('evidence', ''),
                    'width': 3 if r['strength'] > 1 else 1,
                    'dashed': r['type'] == 'related_to',
                    'arrow': r['type'] != 'related_to',
                })
        return edges

    def _compute_centrality(self, nodes: List[Dict], edges: List[Dict]) -> List[Dict]:
        degree: Dict[str, int] = defaultdict(int)
        for e in edges:
            degree[e['from']] += 1
            degree[e['to']] += 1
        max_deg = max(degree.values(), default=1)
        for n in nodes:
            d = degree[n['id']]
            n['degree'] = d
            n['centrality'] = round(d / max_deg, 3)
            n['size'] = int(n['size'] + d * 3)
        return nodes

    # ── Summary & Utilities ───────────────────────────────────────────────────

    def _chapter_summary(self, nodes: List[Dict], edges: List[Dict]) -> Dict:
        concepts = sorted([n for n in nodes if n['type'] == 'CONCEPT'],
                          key=lambda n: n['degree'], reverse=True)[:3]
        top_names = [n['label'] for n in concepts]
        typed = Counter(e['type'] for e in edges if e['type'] != 'related_to')
        dominant = typed.most_common(1)[0][0] if typed else 'related_to'
        return {
            'central_concepts': top_names,
            'dominant_relationship': dominant,
            'insight': (
                f"This chapter centres on {', '.join(top_names[:2]) if top_names else 'various concepts'}. "
                f"The most common relationship is '{dominant.replace('_', ' ')}'."
            )
        }

    def _count_types(self, nodes):
        c: Dict[str, int] = defaultdict(int)
        for n in nodes: c[n['type']] += 1
        return dict(c)

    def _top_nodes(self, nodes, edges, n):
        degree: Dict[str, int] = defaultdict(int)
        for e in edges:
            degree[e['from']] += 1
            degree[e['to']] += 1
        id_map = {node['id']: node for node in nodes}
        ranked = sorted(degree.items(), key=lambda x: x[1], reverse=True)[:n]
        return [{'name': id_map[nid]['label'], 'type': id_map[nid]['type'],
                 'connections': cnt, 'color': id_map[nid]['color']['bg']}
                for nid, cnt in ranked if nid in id_map]

    def _clean_text(self, text):
        text = re.sub(r'---?PAGE_\d+---?', ' ', text)
        text = re.sub(r'\[\d+\]', '', text)
        text = re.sub(r'https?://\S+', '', text)
        text = re.sub(r'\n{3,}', '\n\n', text)
        return text.strip()

    def _sentences(self, text):
        return [s.strip() for s in re.split(r'(?<=[.!?])\s+', text) if len(s.strip()) > 20]

    def _snippet(self, text, pos, name, window=120):
        start = max(0, pos - window)
        end = min(len(text), pos + len(name) + window)
        return text[start:end].replace('\n', ' ')[:200]

    def _make_id(self, name):
        return re.sub(r'\W+', '_', name.lower()).strip('_')


storygraph_service = StoryGraphService()