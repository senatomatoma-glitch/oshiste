const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

const TEAM_CARD = read('assets/team-card.js');
const TEAMS = JSON.parse(read('data/idol_teams.json'));

/*
 * 🎸 록 밴드·캐릭터 팀 카드 배지 (2026-12-28 세나님 IMG_5475~5477 지시 + 4,424팀 전수 감사)
 *  - アーティスト / 아티스트 / artist / band 표시가 있거나 category 에 'artist' 인 팀에는
 *    '地下' / '지하' 배지를 절대 렌더링하지 않는다(아티스트 배지만).
 *  - target_type === 'character' 인 팀에도 '地下' / '지하' 배지를 띄우지 않는다(캐릭터 배지만).
 *  - data/idol_teams.json 의 비아이돌 아티스트는 category === 'artist', 캐릭터·애니송 팀은 underground 해제.
 */

function makeNode(tag, text) {
  const classes = new Set();
  const node = {
    nodeType: 1,
    tagName: String(tag || 'div').toUpperCase(),
    id: '',
    hidden: false,
    attrs: {},
    dataset: {},
    style: {},
    href: '',
    childNodes: [],
    parentNode: null,
    _text: text == null ? '' : String(text),
    _inner: null,
    offsetWidth: 0,
    classList: {
      add(c) { classes.add(c); },
      remove(c) { classes.delete(c); },
      contains(c) { return classes.has(c); },
      toggle(c, on) { const w = on === undefined ? !classes.has(c) : !!on; if (w) classes.add(c); else classes.delete(c); return w; }
    },
    get className() { return Array.from(classes).join(' '); },
    set className(v) { classes.clear(); String(v || '').split(/\s+/).filter(Boolean).forEach((c) => classes.add(c)); },
    get children() { return this.childNodes; },
    get textContent() { if (this.childNodes.length) return this.childNodes.map((c) => c.textContent).join(''); return this._text; },
    set textContent(v) { this._text = String(v == null ? '' : v); this.childNodes.length = 0; },
    get innerHTML() { return this._inner || ''; },
    set innerHTML(v) { this._inner = String(v == null ? '' : v); this.childNodes.length = 0; this._text = ''; },
    appendChild(child) { child.parentNode = this; this.childNodes.push(child); return child; },
    insertBefore(child, ref) {
      child.parentNode = this;
      const i = this.childNodes.indexOf(ref);
      if (i < 0) this.childNodes.push(child); else this.childNodes.splice(i, 0, child);
      return child;
    },
    setAttribute(k, v) { this.attrs[k] = String(v); if (k === 'id') this.id = String(v); if (k === 'class') this.className = v; },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; },
    addEventListener() {}, removeEventListener() {},
    querySelectorAll() { return []; }, querySelector() { return null; },
    contains() { return false; }, focus() {}, closest() { return null; }, remove() {}
  };
  return node;
}
function walk(node, out) { (out = out || []).push(node); (node.childNodes || []).forEach((c) => walk(c, out)); return out; }
function byClass(root, cls) {
  return walk(root).filter((n) => n.nodeType === 1 && String(n.className || '').split(/\s+/).includes(cls));
}

function loadTeamCard(lang, teamsDoc) {
  const docs = {
    'data/idol_teams.json': teamsDoc || TEAMS,
    'data/idol_teams_web.json': teamsDoc || TEAMS,
    'data/team_videos.json': JSON.parse(read('data/team_videos.json')),
    'data/oshi_boards.json': JSON.parse(read('data/oshi_boards.json')),
    'data/team_cheki_prices.json': JSON.parse(read('data/team_cheki_prices.json')),
    'data/team_social.json': JSON.parse(read('data/team_social.json')),
    'data/idol_member_followers_web.json': JSON.parse(read('data/idol_member_followers_web.json'))
  };
  const fetchFake = (url) => {
    const base = String(url).split('?')[0];
    if (!Object.prototype.hasOwnProperty.call(docs, base)) {
      return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve(null) });
    }
    const doc = docs[base];
    return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(doc) });
  };
  const body = makeNode('body');
  const docEl = makeNode('html');
  docEl.attrs['data-lang'] = lang;
  const document = {
    body, readyState: 'complete', documentElement: docEl,
    getElementById() { return null; }, querySelector() { return null; }, querySelectorAll() { return []; },
    createElement(tag) { return makeNode(tag); },
    addEventListener() {}, removeEventListener() {}, contains() { return false; }, dispatchEvent() {}
  };
  const store = {};
  const ctx = {
    console, document,
    localStorage: {
      getItem(k) { return Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null; },
      setItem(k, v) { store[k] = String(v); }, removeItem(k) { delete store[k]; }
    },
    fetch: fetchFake,
    setTimeout() { return 1; }, clearTimeout() {},
    MutationObserver: function () { this.observe = () => {}; },
    CustomEvent: function (type, opts) { this.type = type; this.detail = opts && opts.detail; }
  };
  ctx.window = ctx;
  vm.createContext(ctx);
  vm.runInContext(TEAM_CARD, ctx);
  return { api: ctx.window.OshisteTeamCard, document };
}
const flush = () => new Promise((resolve) => setImmediate(resolve));
async function settle() { for (let i = 0; i < 10; i++) await flush(); }

function badgeTexts(api, document) {
  const overlay = document.body.childNodes.find((n) => n.id === 'team-card-overlay');
  assert.ok(overlay, 'team card overlay');
  return byClass(overlay, 'tc-badge');
}

test('팀 카드: 아티스트·밴드에는 地下/지하 배지를 띄우지 않는다(04 Limited Sazabys)', async () => {
  for (const [lang, artistLabel] of [['ko', '아티스트'], ['ja', 'アーティスト']]) {
    const { api, document } = loadTeamCard(lang);
    api.open('04 Limited Sazabys', null, { target: 'artist', category: 'underground' });
    await settle();
    const list = badgeTexts(api, document);
    const texts = list.map((b) => b.textContent);
    assert.ok(texts.includes(artistLabel), lang + ' ' + JSON.stringify(texts));
    assert.ok(!texts.some((t) => t === '地下' || t === '지하'), lang + ' ' + JSON.stringify(texts));
    assert.equal(byClass(list[0].parentNode, 'tc-badge--under').length, 0, 'no underground badge class');
  }
});

test('팀 카드: artist·band·character 팀은 地下 배지 없이 해당 배지만 — category 는 | 목록 포함 판정', async () => {
  const teamsDoc = JSON.parse(JSON.stringify(TEAMS));
  teamsDoc.teams.push({ name: 'TEST ARTIST ONE', nameKo: '테스트 아티스트', gender: null, category: 'artist|underground', genres: [], target_type: 'idol', sources: ['curated'], eventCount: 1, evidence: '' });
  teamsDoc.teams.push({ name: 'TEST BAND TWO', nameKo: '테스트 밴드', gender: null, category: 'underground', genres: [], target_type: 'band', sources: ['curated'], eventCount: 1, evidence: '' });
  teamsDoc.teams.push({ name: 'TEST ARTIST THREE', nameKo: '테스트 아티스트3', gender: null, category: 'underground', genres: [], target_type: 'artist', sources: ['curated'], eventCount: 1, evidence: '' });
  teamsDoc.teams.push({ name: 'TEST CHARACTER FOUR', nameKo: '테스트 캐릭터4', gender: null, category: 'underground', genres: [], target_type: 'character', sources: ['curated'], eventCount: 1, evidence: '' });
  for (const [name, lang, artistLabel] of [['TEST ARTIST ONE', 'ko', '아티스트'], ['TEST ARTIST ONE', 'ja', 'アーティスト'], ['TEST BAND TWO', 'ko', '아티스트'], ['TEST ARTIST THREE', 'ko', '아티스트'], ['TEST ARTIST THREE', 'ja', 'アーティスト'], ['TEST CHARACTER FOUR', 'ko', '캐릭터'], ['TEST CHARACTER FOUR', 'ja', 'キャラクター']]) {
    const { api, document } = loadTeamCard(lang, teamsDoc);
    api.open(name, null, { category: 'underground' });
    await settle();
    const texts = badgeTexts(api, document).map((b) => b.textContent);
    assert.ok(texts.includes(artistLabel), name + ' ' + lang + ' ' + JSON.stringify(texts));
    assert.ok(!texts.some((t) => t === '地下' || t === '지하'), name + ' ' + lang + ' ' + JSON.stringify(texts));
  }
});

test('팀 카드: 데이터에 없는 팀의 fallback target 이 artist·character 여도 地下 배지를 숨긴다', async () => {
  for (const [target, lang, label] of [['artist', 'ja', 'アーティスト'], ['character', 'ja', 'キャラクター'], ['character', 'ko', '캐릭터']]) {
    const { api, document } = loadTeamCard(lang);
    api.open('UNKNOWN TEAM FALLBACK TEST', null, { category: 'underground', target });
    await settle();
    const texts = badgeTexts(api, document).map((b) => b.textContent);
    assert.ok(texts.includes(label), target + ' ' + lang + ' ' + JSON.stringify(texts));
    assert.ok(!texts.some((t) => t === '地下' || t === '지하'), target + ' ' + lang + ' ' + JSON.stringify(texts));
  }
});

test('데이터: 비아이돌 록 밴드는 category artist 로 분리돼 있다', () => {
  const names = ['04 Limited Sazabys', 'Age Factory', 'coldrain', 'SiM', 'HEY-SMITH', '10-FEET',
    'マキシマム ザ ホルモン', 'SUPER BEAVER', 'BLUE ENCOUNT', 'THE ORAL CIGARETTES', 'KANA-BOON'];
  const byName = new Map(TEAMS.teams.map((t) => [t.name, t]));
  for (const n of names) {
    const t = byName.get(n);
    assert.ok(t, n + ' exists in idol_teams.json');
    assert.equal(t.category, 'artist', n);
    assert.equal(t.target_type, 'artist', n);
  }
  // 일반 아이돌 팀의 category 는 그대로 underground/major
  assert.equal(byName.get('=LOVE') ? byName.get('=LOVE').category : 'major', 'major');
  assert.ok(TEAMS.teams.filter((t) => t.category === 'artist').length >= names.length);
});

test('데이터: 감사(audit-non-idol) 결과 — 아이돌 10팀 artist 해제 · 비아이돌 17팀 artist · 캐릭터 10팀 地下 해제', () => {
  const byName = new Map(TEAMS.teams.map((t) => [t.name, t]));
  for (const n of ['FRUITS ZIPPER', 'CANDY TUNE', 'SWEET STEADY', 'CUTIE STREET', 'BEYOOOOONDS', '乃木坂46', 'Juice=Juice', 'iLiFE!', 'ME:I', 'Number_i']) {
    const t = byName.get(n);
    assert.ok(t, n);
    assert.equal(t.target_type, 'idol', n + ' target_type idol');
  }
  // 2027-01-01 자정 롤오버로 이벤트가 없어 공개 teams 목록에서 빠진 'LiSA' 는 제외(분류 규칙은 그대로).
  for (const n of ['Mrs. GREEN APPLE', 'MISIA', '04 Limited Sazabys', '初音ミク', '四星球', 'Ayumu Imazu', 'CHiCO with HoneyWorks', 'coldrain', 'マカロニえんぴつ', 'Age Factory', 'Dannie May', 'NELKE', 'きゃりーぱみゅぱみゅ', 'ちゃんみな', 'トップシークレットマン', 'ネクライトーキー']) {
    const t = byName.get(n);
    assert.ok(t, n);
    assert.equal(t.category, 'artist', n + ' category artist');
  }
  for (const n of ['FLOW', 'angela', 'PENGUIN RESEARCH', "Poppin'Party", 'i☆Ris', 'いきづらい部！', 'プリキュアシンガーズ', '夏川椎菜', '夢限大みゅーたいぷ', '青木陽菜']) {
    const t = byName.get(n);
    assert.ok(t, n);
    assert.notEqual(t.category, 'underground', n + ' underground 해제');
  }
  for (const t of TEAMS.teams) {
    if (t.name === '中島健人') continue; // 감사에서도 모호로 보류 — 그대로 둔다
    const tt = String(t.target_type || '').toLowerCase();
    if ((tt === 'artist' || tt === 'character') && t.category === 'underground') {
      assert.fail(t.name + ' still 地下|' + tt);
    }
  }
});

test('데이터: 2026-12-28 캡처(IMG_5484~5490) — 성우 4팀 地下 해제(artist) · ルートプリュフォール 별칭 병합 · 脱出ゲーム 팀 제거', () => {
  const byName = new Map(TEAMS.teams.map((t) => [t.name, t]));
  // KoeLaLa Vol.5 성우 3인 + 東雲はる — 12/28 하루 한정 팀이라 날짜가 지나면 팀 DB에서 빠질 수 있다(롤오버).
  for (const n of ['鶴野有紗', '実波真白', '濵川明那', '東雲はる']) {
    const t = byName.get(n);
    if (!t) continue;
    assert.equal(t.category, 'artist', n + ' category artist');
    assert.equal(t.target_type, 'artist', n + ' target_type artist');
  }
  const alias = byName.get('≪√PlusF✯rt≫~ルートプリュフォール~');
  const canon = byName.get('ルートプリュフォール');
  if (alias && canon) {
    assert.equal(alias.aliasOf, 'ルートプリュフォール');
    assert.ok(Array.isArray(canon.aliases) && canon.aliases.includes('≪√PlusF✯rt≫~ルートプリュフォール~'));
    assert.ok(!alias.photo, '별칭 행은 정본 프로필 사본을 갖지 않는다');
  }
  // 脱出ゲーム 이벤트에서만 나오던 이름은 팀 DB에 없다.
  assert.ok(!byName.has('DJ shotac'));
  assert.ok(!byName.has('柊優花（声のみ）'));
});

test('데이터: 2026-12-28 아카네 전수 QA 확정 174건 — 재분류 33팀 artist · 비팀 표기 43개 제외 · 별칭 16쌍 aliasOf', () => {
  const byName = new Map(TEAMS.teams.map((t) => [t.name, t]));
  const norm = (s) => String(s || '').normalize('NFKC').toLowerCase().replace(/[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+/g, '');
  const RECLASS = ["DJ EVANGELION", "DJ Noriken", "DJ Shimamura", "DJシーザー", "DJダイノジ", "DJ和", "DJ後藤まりこ", "Days,near LAND", "電脳ヒメカ", "DeNeel", "Lavt", "NEE", "muque", "実波真白", "吉武千颯", "濵川明那", "鶴野有紗", "中井和哉", "入野自由", "古川慎", "大橋誉志光", "天﨑滉平", "小澤亜李", "川島零士", "斉藤壮馬", "緑川光", "蒼井翔太", "豊永利行", "近藤孝行", "野島健児", "野島裕史", "阪口大助", "雨宮天"];
  for (const n of RECLASS) {
    const t = byName.get(n);
    if (!t) continue; // 날짜 롤오버로 팀 DB에서 빠졌으면 건너뜀
    assert.equal(t.category, 'artist', n + ' category artist');
    assert.equal(t.target_type, 'artist', n + ' target_type artist');
  }
  const NON_TEAM = ["ANISAMA FUKUOKA 2027", "ARABAKI ROCK FEST.27", "COMING KOBE27", "COUNTDOWN＋Alpha 2026→2027", "DEAD POP FESTiVAL 2027", "GMO SONIC 2027", "GO OUT JAMBOREE 2027", "KOBE MELLOW CRUISE 2027", "LISANI! TOKYO 2027", "MEGA VEGAS 2027", "SAKAE SP-RING 2027", "STARCORE MUSIC 年末感謝祭", "SYNCHRONICITY'27", "VIVA LA ROCK 2027", "docomo presents THE MUSIC STADIUM 2027", "その他", "and more...?", "《DJ》", "《客演》", "なし", "シークレットゲスト", "ワンマンライブ", "主催ライブ", "他", "定期ライブ", "B. 和佐田達彦 / Ds. ファンキー末吉", "Ba. 永田雄樹 (JABBERLOOP / POLYPLUS)", "Ba.IKUO", "Cl. Akane", "Cl. 辻本美博 (POLYPLUS / Calmera)", "DJ shotac", "Dr. 横田誓哉 (chang Project)", "Gt. 橋本孝太", "Gt.Kenshiro", "MC Kai", "O.A. ミズキ弾き語り(仮)", "Shom [DJ] Kimists(THE GAME SHOP", "UNVEIL【DJ】Kimists(THE GAME SHOP)", "Vo. 二井原実 / G. 橘高文彦", "dj: PMcK/bodymovers", "ビンゴ大会 (やすだ司会)", "枕芸者しと ワンマンライブ", "柊優花（声のみ）"];
  for (const n of NON_TEAM) assert.ok(!byName.has(n), n + ' 은 팀 DB에 없어야 한다');
  const NEW_ALIASES = [["DA•BAMBI", "DA・BAMBI"], ["虹色幻想曲〜プリズムファンタジア〜", "虹色幻想曲～プリズム・ファンタジア～"], ["まちだガールズクワイア", "まちだガールズ・クワイア"], ["Re:♡", "Re:♡【りらいく】"], ["べロティカ", "ベロティカ"], ["MOZU", "MØZU"], ["#PANnana", "#PANnana-パンダの指は実は7本ある。-"], [".BPM", "ドットビーピーエム"], ["Sophia la Mode", "Sophià la Mode"], ["spiralia", "spiralia【スピラリア】"], ["ELEVYZ [ONEMAN]", "ELEVYZ"], ["きのホ｡(kinopo)", "きのホ。"], ["ミスティア!(Mystear)", "ミスティア！"], ["うゆみゆう(兎遊みゆう)", "うゆみゆう"], ["ウイバナ Webana. (We=MUKASHIBANASHI)", "ウイバナ         webana."], ["中夢結（なかゆめり）", "中夢結"]];
  for (const [alias, canon] of NEW_ALIASES) {
    const row = byName.get(alias);
    const canonRow = byName.get(canon);
    if (row) {
      assert.equal(norm(row.aliasOf), norm(canon), alias + ' aliasOf');
      assert.ok(!row.photo, alias + ' 별칭 행은 정본 프로필 사본을 갖지 않는다');
    }
    if (canonRow) {
      assert.ok(Array.isArray(canonRow.aliases) && canonRow.aliases.includes(alias), canon + ' aliases 에 ' + alias);
    }
  }
});

test('데이터: 2026-12-28 아카네 전수 QA 확인 필요 배치 — 메이저 8 · artist 11 · 주석 5 정리 · 별칭 15쌍', () => {
  const byName = new Map(TEAMS.teams.map((t) => [t.name, t]));
  const norm = (s) => String(s || '').normalize('NFKC').toLowerCase().replace(/[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+/g, '');
  const MAJOR = ['FRUITS ZIPPER', 'Snow Man', 'Aぇ! group', 'HANA(B-RAVE所属ガールズグループ)', 'ILLIT', '乃木坂46', '超ときめき♡宣伝部', 'ももいろクローバーZ'];
  for (const n of MAJOR) {
    const t = byName.get(n);
    if (!t) continue; // 날짜 롤오버로 팀 DB에서 빠졌으면 건너뜀
    assert.equal(t.category, 'major', n + ' category major');
    assert.equal(t.target_type, 'idol', n + ' target_type idol');
  }
  const ARTIST = ['前澤(@maezawa_lab)', '前田佳織里', 'ウルトラ寿司ふぁいやー', 'JILUKA', 'サカナクション', 'すごいバンド名にしたかった。', 'Goo Goo Goo', 'Jo(ex.SOLZICK)', 'ハヤシケイ', '三島想平', '大石裕太郎'];
  for (const n of ARTIST) {
    const t = byName.get(n);
    if (!t) continue;
    assert.equal(t.category, 'artist', n + ' category artist');
    assert.equal(t.target_type, 'artist', n + ' target_type artist');
  }
  // 출연 형태 주석((O.A)/(BAND SET))은 이름에서 떼고, 행사명 MERRY POP 은 팀이 아니다.
  for (const old of ['Goo Goo Goo (O.A)', 'あま神まりあ(BAND SET)', 'ハヤシケイ(BAND SET)', '三島想平(BAND SET)', '大石裕太郎(BAND SET)', 'MERRY POP (GRINOAH · Lumi Prima 외)']) {
    assert.ok(!byName.has(old), old + ' 은 팀 DB에 없어야 한다');
  }
  const mari = byName.get('あま神まりあ');
  if (mari) assert.equal(mari.target_type, 'idol', 'あま神まりあ 은 아이돌');
  const ALIASES = [
    ['±♡(ex.MeMeQ)', '±♡（プラマイハート）'],
    ['ベンジャス!(ex.BenjaminJasmine)', 'ベンジャス！'],
    ['逆転ねこぱんちっ！(ex.#あんのわーるど)', '逆転ねこぱんちっ！'],
    ['Lily(アイドル)', 'Lily'],
    ['Magi(アイドル)', 'Magi'],
    ['zocx（荼緒あいみ・天國３ゅ姫・千椿真夢)', 'ZOCX'],
    ['Aurora(アイドル)', 'Aurora'],
    ['Cotton Candy (京都女子大学)', 'Cotton Candy'],
    ['SUZUNE(鈴音)', 'SUZUNE'],
    ['松永天馬(アーバンギャルド)', '松永天馬'],
    ["西尾桃子（Mi'Line Hearts）", '西尾桃子'],
    ['日向坂46', '히나타자카46 (日向坂46)'],
    ['櫻坂46', '사쿠라자카46 (櫻坂46)'],
    ['ワガマき', 'ワガママきいて??'],
    ['來未あい', '来未あい'],
  ];
  for (const [alias, canon] of ALIASES) {
    const row = byName.get(alias);
    const crow = byName.get(canon);
    if (row) {
      assert.equal(norm(row.aliasOf), norm(canon), alias + ' aliasOf');
      assert.ok(!row.photo, alias + ' 별칭 행은 정본 프로필 사본을 갖지 않는다');
    }
    if (crow) assert.ok(Array.isArray(crow.aliases) && crow.aliases.includes(alias), canon + ' aliases 에 ' + alias);
  }
  // 보류 2쌍(별개 팀) — 병합하지 않는다.
  for (const [alias, canon] of [['シャルロット', 'Charlotte'], ['Lexari♡R', 'PRiYAnCeR']]) {
    const row = byName.get(alias);
    const crow = byName.get(canon);
    if (row) assert.ok(!row.aliasOf, alias + ' 은 병합하지 않는다');
    if (crow) assert.ok(!(crow.aliases || []).includes(alias), canon + ' 에 ' + alias + ' 별칭 없음');
  }
});

test('데이터: 2026-12-28 T-402 — テディアンドロイド(남성 7인조 아이돌) · V계 밴드 5팀 artist 분리', async () => {
  const byName = new Map(TEAMS.teams.map((t) => [t.name, t]));
  // テディアンドロイド — idol(地下) · nameKo '테디 안드로이드' · 멤버 7명 프로필/사진
  //  (이벤트가 12/28 하루라 날짜 롤오버 후 팀 DB 에서 빠질 수 있다 — 그 시점부터는 검증을 건너뛴다.)
  const teddy = byName.get('テディアンドロイド');
  if (teddy) {
    assert.equal(teddy.category, 'underground');
    assert.equal(teddy.target_type, 'idol');
    assert.equal(teddy.gender, 'male');
    assert.equal(teddy.nameKo, '테디 안드로이드');
    assert.equal(teddy.links.x, 'https://x.com/Teddy_Android');
    assert.equal(teddy.links.youtube, 'https://www.youtube.com/@Teddy_Android');
    assert.equal((teddy.memberProfiles || []).length, 7);
    assert.equal((teddy.memberProfiles || []).filter((m) => m.photo && m.xUrl).length, 7);
  }
  // V계 밴드 5팀 — 팀 DB에 남아 있으면(지금은 ジグソウ·ミスイ) category·target_type 모두 artist
  for (const n of ['ジグソウ', '月時雨に花束を', 'FUR', '蜈蚣', 'ミスイ']) {
    const t = byName.get(n);
    if (!t) continue; // 공연 제외·날짜 롤오버로 팀 DB에서 빠질 수 있음
    assert.equal(t.category, 'artist', n + ' category artist');
    assert.equal(t.target_type, 'artist', n + ' target_type artist');
  }
  // ジグソウ 팀 카드는 アーティスト 배지만 — 地下 배지 금지
  if (byName.get('ジグソウ')) {
    for (const [lang, artistLabel] of [['ko', '아티스트'], ['ja', 'アーティスト']]) {
      const { api, document } = loadTeamCard(lang);
      api.open('ジグソウ', null, { target: 'artist', category: 'artist' });
      await settle();
      const texts = badgeTexts(api, document).map((b) => b.textContent);
      assert.ok(texts.includes(artistLabel), lang + ' ' + JSON.stringify(texts));
      assert.ok(!texts.some((t) => t === '地下' || t === '지하'), lang + ' ' + JSON.stringify(texts));
    }
  }
});
