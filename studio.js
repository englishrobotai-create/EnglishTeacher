const grid = document.querySelector('#grid');
const dialog = document.querySelector('#lesson');
const player = dialog.querySelector('video');
const typeLabel = item => item.words ? '5 İngilizce kelime' : 'Konuşma kalıbı';

function element(tag, value, className) {
  const node = document.createElement(tag);
  node.textContent = value;
  if (className) node.className = className;
  return node;
}

function watch(item) {
  document.querySelector('#kind').textContent = typeLabel(item);
  document.querySelector('#title').textContent = item.phrase;
  document.querySelector('#translation').textContent = item.translation;
  const rows = (item.words || item.examples || []).map(pair => {
    const row = element('article', pair.english);
    row.append(element('span', pair.turkish));
    return row;
  });
  document.querySelector('#examples').replaceChildren(...rows);
  player.src = item.video;
  dialog.showModal();
  player.play().catch(() => {});
}

function render(filter) {
  const items = lessons.filter(item => filter === 'all' || filter === (item.words ? 'words' : 'phrase'));
  grid.replaceChildren();
  document.querySelector('#count').textContent = items.length + ' ders';
  items.forEach(item => {
    const card = element('button', '', 'card' + (item.words ? ' words' : ''));
    const title = element('strong', item.phrase);
    title.lang = 'en';
    const play = element('span','▶','play');
    play.setAttribute('aria-hidden','true');
    card.append(element('span',typeLabel(item).toLocaleUpperCase('tr'),'tag'),title,element('span',item.translation,'sub'),play);
    card.onclick = () => watch(item);
    grid.append(card);
  });
}

document.querySelectorAll('[data-f]').forEach(button => {
  button.onclick = () => {
    document.querySelector('[data-f][aria-pressed=true]').setAttribute('aria-pressed',false);
    button.setAttribute('aria-pressed',true);
    render(button.dataset.f);
  };
});
document.querySelector('#start').onclick = () => watch(lessons[0]);
document.querySelector('#close').onclick = () => dialog.close();
dialog.setAttribute('aria-labelledby','title');
dialog.addEventListener('close', () => {player.pause();player.removeAttribute('src');player.load();});
render('all');
