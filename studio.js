const $ = s => document.querySelector(s);
const all = s => [...document.querySelectorAll(s)];
const storageKey = "english-teacher:saved";
let saved = new Set();
try { saved = new Set(JSON.parse(localStorage.getItem(storageKey) || '[]')); } catch {}
const sync = () => all('.save').forEach(btn => {
  btn.hidden = false;
  btn.setAttribute('aria-pressed',saved.has(btn.dataset.id));
  btn.title = saved.has(btn.dataset.id) ? 'Kayıtlardan çıkar' : 'Dersi kaydet';
});
sync();
$('.saved').hidden = false;
const menu = $('.mobile-menu');
document.addEventListener('click',e => { if (!menu.contains(e.target) || e.target.closest('a')) menu.open=false; });
document.addEventListener('keydown',e => { if(e.key==='Escape') menu.open=false; });
let update = () => {};
all('.save').forEach(btn => btn.onclick = () => {
  const next = new Set(saved);
  const key = btn.dataset.id;
  if (next.has(key)) next.delete(key); else next.add(key);
  try { localStorage.setItem(storageKey, JSON.stringify([...next])); }
  catch { alert('Kaydetmek için tarayıcının site verilerine izin ver.'); return; }
  saved = next;
  sync(); update();
});
if ($('#dersler')) {
  const search = $('#search'), cards = all('.card'), more = $('#more');
  const clean = s => s.toLowerCase().replaceAll('ı','i').normalize('NFD').replace(/[\u0300-\u036f’']/g,'').trim();
  const strings = cards.map(c => clean([c.querySelector('h3').textContent,c.querySelector('p').textContent,c.dataset.search].join(' ')));
  let kind = 'all', limit = 12;
  $('.filters').hidden = $('.search').hidden = false;
  update = () => {
    const term = clean(search.value);
    let n=0;
    cards.forEach((c,i) => {
      const ok = (kind==='all'||c.dataset.type===kind||(kind==='saved'&&saved.has(c.querySelector('button').dataset.id))) && strings[i].includes(term);
      c.hidden = !ok || ++n>limit;
    });
    $('.sectiontitle h2').textContent = kind==='saved'?'Kaydettiklerim':'Dersler';
    $('#count').textContent = n+' ders';
    more.hidden = n<=limit;
    $('#empty').hidden = !!n;
    $('#empty').textContent = kind==='saved'&&!term?'Henüz ders kaydetmedin. Bir kartın sağ üstündeki simgeye dokunarak bu tarayıcıya kaydedebilirsin.':'Ders bulunamadı. Başka bir kelime veya kategori dene.';
    all('[data-kind]').forEach(btn=>btn.setAttribute('aria-pressed',btn.dataset.kind===kind));
  };
  const select = k => { kind=k;limit=12;update(); };
  search.oninput=()=>select(kind);
  more.onclick=()=>{limit+=12;update();};
  all('[data-kind]').forEach(btn=>btn.onclick=()=>{
    if(kind==='saved') history.replaceState(null,'','#dersler');
    select(btn.dataset.kind);
  });
  const navigate=()=>{
    search.value='';
    select(location.hash==='#kayitlar'?'saved':'all');
    if(kind==='saved') $('#dersler').scrollIntoView();
  };
  window.addEventListener('hashchange',navigate);
  $('.saved').onclick=e=>{e.preventDefault();if(location.hash!=='#kayitlar') history.pushState(null,'','#kayitlar');navigate();};
  window.addEventListener('pageshow',()=>{try{saved=new Set(JSON.parse(localStorage.getItem(storageKey)||'[]'));sync();update();}catch{}});
  navigate();
}
