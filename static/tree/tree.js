(async function () {
    const box = document.getElementById('tree-chart');
    const info = document.getElementById('tree-info');
    const search = document.getElementById('tree-search');
    const ROOT = 'root';
    const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
    let people;
    try {
        const r = await fetch(box.dataset.json);
        if (!r.ok) throw new Error(r.status);
        people = await r.json();
    } catch (e) {
        box.textContent = 'Не удалось загрузить данные древа.';
        return;
    }
    const byId = new Map(people.map(p => [p.id, p]));
    const fullName = d => [d.surname, d.given].filter(Boolean).join(' ') + (d.married.length ? ` (${d.married.join(', ')})` : '');

    // Условная карточка автора: соединяет линии отца и матери в одно древо.
    const find = (s, g) => people.find(p => p.data.surname === s && p.data.given === g);
    const parents = [find('Поляков', 'Станислав Николаевич'), find('Малетина', 'Антонина Андреевна')].filter(Boolean);
    const root = { id: ROOT, data: { gender: '', given: 'Автор архива', surname: '', married: [] }, rels: { parents: parents.map(p => p.id), spouses: [], children: [] } };
    parents.forEach(p => p.rels.children.push(ROOT));
    people.push(root);
    byId.set(ROOT, root);

    const life = d => d.birth && d.death ? `${d.birth} – ${d.death}` : d.birth ? `род. ${d.birth}` : d.death ? `ум. ${d.death}` : '';
    const chart = f3.createChart('#tree-chart', people)
        .setTransitionTime(600).setCardXSpacing(230).setCardYSpacing(130).setSingleParentEmptyCard(false);
    const card = chart.setCardHtml().setCardInnerHtmlCreator(n => {
        const d = n.data.data;
        return `<div class="tree-card"><b>${esc(d.surname || d.given)}</b>` +
            (d.surname ? `<span>${esc(d.given)}</span>` : '') + (life(d) ? `<small>${esc(life(d))}</small>` : '') +
            (d.page ? `<a class="tree-page" href="${esc(box.dataset.base + d.page)}">Открыть страницу →</a>` : '') + '</div>';
    });

    function showInfo(id) {
        const { data: d } = byId.get(id);
        info.hidden = id === ROOT;
        if (info.hidden) return;
        const rows = (d.events || []).map(e =>
            `<dt>${esc(e.label)}</dt><dd>${esc([e.value, e.date, e.place].filter(Boolean).join(', '))}` +
            (e.note ? `<small>${esc(e.note)}</small>` : '') + '</dd>').join('');
        info.innerHTML = `<h2>${esc(fullName(d))}</h2>` +
            (d.page ? `<a href="${esc(box.dataset.base + d.page)}">Страница с фото и документами</a>` : '') +
            (rows ? `<dl>${rows}</dl>` : '') + d.notes.map(n => `<p>${esc(n)}</p>`).join('') +
            (d.private ? '<p>Подробности не показаны: человек, возможно, жив.</p>' : '') +
            (d.sources.length ? `<small>Источники: ${esc(d.sources.join('; '))}</small>` : '');
    }
    function focus(id, initial) {
        chart.updateMainId(id);
        chart.updateTree({ initial: !!initial, tree_position: 'fit' });
        showInfo(id);
        history.replaceState(null, '', id === ROOT ? location.pathname : '#' + id);
    }
    // Клик по ссылке открывает страницу, клик по остальной карточке перестраивает древо.
    card.setOnCardClick((e, n) => { if (!e.target.closest('.tree-page')) focus(n.data.id); });
    document.getElementById('tree-home').onclick = () => { search.value = ''; focus(ROOT); };

    const options = new Map();
    people.filter(p => p.id !== ROOT).forEach(p => {
        let label = fullName(p.data) + (life(p.data) ? `, ${life(p.data)}` : '');
        if (options.has(label)) label += ` [${p.id}]`;
        options.set(label, p.id);
    });
    document.getElementById('tree-people').append(...[...options.keys()].sort((a, b) => a.localeCompare(b, 'ru')).map(l => new Option('', l)));
    search.oninput = () => { if (options.has(search.value)) focus(options.get(search.value)); };

    const start = () => byId.has(location.hash.slice(1)) ? location.hash.slice(1) : ROOT;
    addEventListener('hashchange', () => focus(start()));
    focus(start(), true);
})();
