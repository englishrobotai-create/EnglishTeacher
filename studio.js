const filters = document.querySelector('.filters');
filters.hidden = false;
filters.addEventListener('click', event => {
  const choice = event.target.closest('button');
  if (!choice) return;
  for (const button of filters.querySelectorAll('button')) {
    button.setAttribute('aria-pressed', String(button === choice));
  }
  let total = 0;
  for (const card of document.querySelectorAll('.card')) {
    card.hidden = choice.dataset.kind !== 'all' && card.dataset.type !== choice.dataset.kind;
    if (!card.hidden) total++;
  }
  document.querySelector('#count').textContent = total + ' ders';
});
