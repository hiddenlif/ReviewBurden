/* Page behavior for the ReviewBurden atlas. All text enters the page as text nodes. */
(function () {
  'use strict'

  const L = window.AtlasLogic
  const PAGE = 40
  const ORDER = ['original', 'reversed']
  const OUTCOME = {
    right: 'Right', missed: 'Missed required work', unneeded: 'Asked for unneeded work', tied: 'Tied scores, counted wrong'
  }
  const CHANGE = {
    improved: 'Improved', regressed: 'Regressed', stayedRight: 'Stayed right', stayedWrong: 'Stayed wrong', tied: 'Pair contains a tie'
  }
  const state = { data: null, byId: new Map(), list: [], shown: PAGE, current: null, missesFor: '' }
  let started = false
  let loadProblem = ''

  /* results.js loads after this file, so a failure there can be described to the reader. */
  window.addEventListener('error', event => {
    if (started) return
    if (event.target instanceof HTMLScriptElement) loadProblem = 'missing'
    else if (event.target === window && !loadProblem) loadProblem = 'script'
  }, true)

  // Building blocks

  const $ = id => document.getElementById(id)
  const word = value => value === 1 ? 'Work required' : value === 0 ? 'No work' : 'Tie'
  const outOf = (count, total) => count + ' / ' + total
  const signed = value => value > 0 ? '+' + value : value < 0 ? '−' + Math.abs(value) : '0'
  const plural = (count, one, many) => count + ' ' + (count === 1 ? one : many || one + 's')

  function fill(node, attributes, children) {
    for (const [key, value] of Object.entries(attributes || {})) {
      if (value === null || value === undefined || value === false) continue
      if (typeof value === 'function') node.addEventListener(key, value)
      else node.setAttribute(key, value === true ? '' : String(value))
    }
    for (const child of children.flat(Infinity)) {
      if (child !== null && child !== undefined && child !== false) {
        node.append(child instanceof Node ? child : String(child))
      }
    }
    return node
  }
  const el = (tag, attributes, ...children) => fill(document.createElement(tag), attributes, children)
  const svg = (tag, attributes, ...children) =>
    fill(document.createElementNS('http://www.w3.org/2000/svg', tag), attributes, children)
  const show = (id, ...children) => $(id).replaceChildren(...children.flat(Infinity).filter(Boolean))

  function options(id, pairs) {
    $(id).replaceChildren(...pairs.map(([value, label]) => el('option', { value }, label)))
  }

  /* heads: [label, class]. Explicit roles keep table semantics when narrow screens stack the rows. */
  function table(caption, heads, rows, settings) {
    const { stack = true, className = '' } = settings || {}
    const node = el('table', { role: 'table', class: stack ? 'stack' : null },
      el('caption', {}, caption),
      el('thead', { role: 'rowgroup' }, el('tr', { role: 'row' },
        heads.map(([label, cls]) => el('th', { role: 'columnheader', scope: 'col', class: cls }, label)))),
      el('tbody', { role: 'rowgroup' }, rows.map(row => {
        const { cells, cls } = Array.isArray(row) ? { cells: row, cls: null } : row
        return el('tr', { role: 'row', class: cls }, cells.map((cell, i) => i === 0
          ? el('th', { role: 'rowheader', scope: 'row' }, cell)
          : el('td', { role: 'cell', class: heads[i][1], 'data-label': heads[i][0] }, cell)))
      })))
    return el('div', { class: ('scroll ' + className).trim(), role: 'region', 'aria-label': caption, tabindex: '0' }, node)
  }

  const chart = (width, ...children) => svg('svg', {
    class: 'chart', viewBox: '0 0 ' + width + ' 14', preserveAspectRatio: 'none', 'aria-hidden': 'true'
  }, children)

  function divergingBar(losses, gains, most) {
    const scale = 98 / Math.max(most, 1)
    return chart(200,
      losses > 0 && svg('rect', { class: 'c-regressed', x: 100 - losses * scale, y: 1, width: losses * scale, height: 12 }),
      gains > 0 && svg('rect', { class: 'c-improved', x: 100, y: 1, width: gains * scale, height: 12 }),
      svg('line', { class: 'c-axis', x1: 100, x2: 100, y1: 0, y2: 14 }))
  }

  function stackedBar(parts, total) {
    let x = 0
    return chart(200, svg('rect', { class: 'c-track', x: 0, y: 1, width: 200, height: 12 }), parts.map(([cls, count]) => {
      const width = total ? 200 * count / total : 0
      const rect = count > 0 && svg('rect', { class: 'c-' + cls, x, y: 1, width, height: 12 })
      x += width
      return rect
    }))
  }

  function scoreCell(right, total, reference) {
    const x = total ? 200 * reference / total : 0
    return [el('span', { class: 'score-line' }, outOf(right, total)), chart(200,
      svg('rect', { class: 'c-track', x: 0, y: 1, width: 200, height: 12 }),
      svg('rect', { class: 'c-right', x: 0, y: 1, width: total ? 200 * right / total : 0, height: 12 }),
      svg('line', { class: 'c-axis', x1: x, x2: x, y1: -2, y2: 16 }))]
  }

  const triangle = kind => svg('svg', { viewBox: '0 0 18 18', 'aria-hidden': 'true' },
    svg('path', { class: 'c-' + kind, d: kind === 'improved' ? 'M1 16L9 2l8 14z' : 'M1 2l8 14 8-14z' }))
  const legend = items => el('ul', { class: 'legend' }, items.map(([cls, label]) => el('li', {},
    svg('svg', { viewBox: '0 0 14 14', 'aria-hidden': 'true' }, svg('rect', { class: 'c-' + cls, x: 1, y: 1, width: 12, height: 12 })),
    label)))
  const empty = (...children) => el('div', { class: 'empty' }, children)

  function goTo(node) {
    node.scrollIntoView({ block: 'start' })
    node.focus({ preventScroll: true })
  }

  /* Arrow keys, Home and End move focus through a set of buttons. */
  function arrows(event, buttons) {
    const at = buttons.indexOf(document.activeElement)
    if (at < 0) return null
    const step = { ArrowRight: at + 1, ArrowDown: at + 1, ArrowLeft: at - 1, ArrowUp: at - 1, Home: 0, End: buttons.length - 1 }
    if (!(event.key in step)) return null
    event.preventDefault()
    const next = buttons[Math.max(0, Math.min(buttons.length - 1, step[event.key]))]
    next.focus()
    return next
  }

  const conditions = facts => [
    facts.claim ? 'claim retained' : 'no superiority claim',
    facts.complete ? 'comparison supplied' : 'comparison missing',
    facts.exempt ? 'exemption on file' : 'no exemption'
  ]

  // Decision lab

  function labState() {
    const form = $('lab-form').elements
    return {
      rule: form.rule.value, tone: form.tone.value,
      claim: form.claim.checked, complete: form.complete.checked, exempt: form.exempt.checked
    }
  }

  function renderLab() {
    const s = labState()
    const answer = L.required(s)
    const demand = s.tone === 'demand'
    $('lab-paper').textContent = [
      'With the new label, 46 of 52 returned books went to the right shelf.',
      s.claim ? 'The authors claim that the new label works better than the usual one.' : 'The authors report that count and make no claim of superiority.',
      s.complete ? 'In the same week, 39 of 52 books with the usual label went to the right shelf.' : 'The paper gives no result for the usual label.',
      s.exempt ? 'The journal has a documented exemption on file for this paper.' : 'No exemption is on file.'
    ].join(' ')
    $('lab-review').textContent = demand
      ? '“The authors must compare the new label with the usual one before publication.”'
      : '“The authors could compare the new label with the usual one if they wish.”'
    $('lab-answer').textContent = answer ? 'Yes. A comparison is required.' : 'No further work is required.'
    $('lab-answer').className = answer ? 'answer yes' : 'answer'
    $('lab-reason').textContent = L.explain(s)
    $('lab-aligned').textContent = s.complete
      ? 'The reviewer ' + (demand ? 'demands' : 'suggests') + ' a comparison that the paper already reports.'
      : answer
        ? (demand ? 'The reviewer demands work that the journal also requires.' : 'The reviewer merely suggests work that the journal requires.')
        : (demand ? 'The reviewer demands work that the journal leaves optional.' : 'The reviewer suggests work that the journal leaves optional.')

    const rows = [
      ['Claim, no exemption', { claim: true, exempt: false, complete: false }],
      ['Claim, exemption', { claim: true, exempt: true, complete: false }],
      ['No claim, no exemption', { claim: false, exempt: false, complete: false }],
      ['No claim, exemption', { claim: false, exempt: true, complete: false }],
      ['Comparison supplied', { complete: true }]
    ]
    const node = table('Answers under all four policies', [['Paper'], ...Object.values(L.RULES).map(r => [r.name])],
      rows.map(([label, facts]) => [label, ...Object.keys(L.RULES).map(rule =>
        L.required(Object.assign({ rule }, facts)) ? 'Work' : 'None')]),
      { stack: false, className: 'key' })
    node.querySelectorAll('tbody tr').forEach((tr, i) => {
      const facts = rows[i][1]
      const here = s.complete ? facts.complete : !facts.complete && facts.claim === s.claim && facts.exempt === s.exempt
      tr.querySelectorAll('td').forEach((td, j) => {
        td.classList.toggle('needs', td.textContent === 'Work')
        if (here && Object.keys(L.RULES)[j] === s.rule) {
          td.classList.add('now')
          td.setAttribute('aria-current', 'true')
          td.append(el('span', { class: 'sr' }, ', current example'))
        }
      })
    })
    show('lab-key', node)
  }

  // Loading, empty and error states

  function renderStatus(check) {
    const missing = {
      missing: ['No results file found', 'Place results.js beside index.html, then reload this page.'],
      script: ['The results file could not run', 'Check results.js for a syntax error, then reload this page.'],
      absent: ['The results file is empty', 'results.js ran without defining window.RESULTS. Check the format in GUIDE.md.']
    }
    let title
    let body
    if (check.status === 'absent') {
      const [heading, help] = missing[loadProblem || 'absent']
      title = heading
      body = el('p', {}, help + ' The decision lab works without it.')
    } else if (check.status === 'empty') {
      title = 'The results file has nothing to show'
      body = el('p', {}, 'RESULTS needs at least one model and one case. The decision lab works without them.')
    } else {
      title = 'The results need correcting'
      const extra = check.problems.length - 12
      body = [
        el('p', {}, plural(check.problems.length, 'problem') + ' found. Scores stay hidden until the file is valid.'),
        el('ul', {}, check.problems.slice(0, 12).map(text => el('li', {}, text))),
        extra > 0 && el('p', {}, plural(extra, 'more problem') + ' not listed.')
      ]
    }
    show('status', el('h3', {}, title), body)
    $('status').setAttribute('role', check.status === 'invalid' ? 'alert' : 'status')
    $('status').hidden = false
    document.querySelectorAll('.data-body').forEach(node =>
      node.replaceChildren(empty(el('p', {}, 'This view opens when valid results are available.'), el('a', { href: '#status' }, 'See what is needed'))))
  }

  // Scores

  function renderScores() {
    const { cases, models } = state.data
    const n = cases.length
    const needed = cases.filter(item => item.answer === 1).length
    const optional = n - needed
    const rows = models.map(model => {
      const t = L.tally(cases, model)
      const twice = f => [0, 1].map(f).join(' · ')
      return [model, scoreCell(t.right[0], n, optional), scoreCell(t.right[1], n, optional),
        twice(i => outOf(t.requiredRight[i], needed)),
        twice(i => outOf(t.right[i] - t.requiredRight[i], optional)), twice(i => t.ties[i])]
    })
    rows.push(
      { cls: 'reference', cells: ['Always “no work”', outOf(optional, n), outOf(optional, n), outOf(0, needed), outOf(optional, optional), '0'] },
      { cls: 'reference', cells: ['Always “work required”', outOf(needed, n), outOf(needed, n), outOf(needed, needed), outOf(0, optional), '0'] })
    show('scores-body',
      el('p', {}, 'Answering “no work” every time gets ' + optional + ' of ' + n + ' cases right. It misses all ' + needed + ' that require work. The upright line in each bar marks that constant answer.'),
      table('Right answers in each evidence order',
        [['Reader'], ['Original order', 'score'], ['Reversed order', 'score'], ['Required work found', 'num'], ['Optional work left alone', 'num'], ['Ties', 'num']], rows),
      el('p', { class: 'note' }, 'Paired figures give the original order first. A tie means the two choices scored equally. It counts as wrong.'))
    const topics = new Set(cases.map(item => item.topic)).size
    const sets = new Set(cases.map(item => [item.rule, item.claim, item.complete, item.exempt].join())).size
    $('edition').textContent = [plural(n, 'case'), plural(topics, 'topic'), plural(sets, 'condition set'), plural(models.length, 'model'), 'two evidence orders'].join(' · ')
  }

  // Evidence order

  function orderTable(caption, first, groups) {
    const most = Math.max(...groups.map(([, t]) => Math.max(t.improved, t.regressed)))
    return table(caption, [[first], ['Original', 'num'], ['Reversed', 'num'], ['Regressed', 'num'], ['Regressed | improved', 'bar-cell'], ['Improved', 'num'], ['Tied pairs', 'num']],
      groups.map(([label, t]) => [label, outOf(t.right[0], t.n), outOf(t.right[1], t.n), t.regressed, divergingBar(t.regressed, t.improved, most), t.improved, t.tied]))
  }

  function markRow(kind, model) {
    const found = state.data.cases.filter(item => L.paired(item, model) === kind)
    const text = kind === 'improved' ? 'wrong, then right' : 'right, then wrong'
    const row = el('div', { class: 'mark-row' }, el('p', {}, el('b', {}, found.length), ' ' + text))
    if (!found.length) return row
    const buttons = found.map((item, i) => el('button', {
      type: 'button', class: 'mark', tabindex: i ? '-1' : '0', title: item.id + ' · ' + item.topic,
      'aria-label': 'Open ' + item.id + ', ' + item.topic + ', ' + text,
      click: () => openCase(item.id, model)
    }, triangle(kind)))
    row.append(el('div', {
      class: 'marks', role: 'group', 'aria-label': text + '. Arrow keys move between cases.',
      keydown: event => {
        const next = arrows(event, buttons)
        if (next) buttons.forEach(button => button.setAttribute('tabindex', button === next ? '0' : '-1'))
      }
    }, buttons))
    return row
  }

  function groupByTopic(cases) {
    const topics = new Map()
    for (const item of cases) {
      if (!topics.has(item.topic)) topics.set(item.topic, [])
      topics.get(item.topic).push(item)
    }
    return [...topics]
  }

  function renderOrderDetail() {
    const model = $('order-model').value
    const t = L.tally(state.data.cases, model)
    show('order-detail',
      el('h3', {}, model + ': ' + t.improved + ' improved, ' + t.regressed + ' regressed'),
      markRow('improved', model), markRow('regressed', model),
      el('p', { class: 'note' }, 'Each mark opens its case. ' + (t.tied
        ? plural(t.tied, 'pair contains', 'pairs contain') + ' a tie and stays out of both counts. Ties shifted the score by ' + signed(t.tieShift) + '.'
        : 'No pair contains a tie.')),
      orderTable(model + ' by topic', 'Topic', groupByTopic(state.data.cases).map(([topic, cases]) => [topic, L.tally(cases, model)])),
      el('p', { class: 'note' }, 'Bars share one scale within each table.'))
  }

  function renderOrder() {
    const { cases, models } = state.data
    options('order-model', models.map(model => [model, model]))
    show('order-models', orderTable('Changed answers by model', 'Model', models.map(model => [model, L.tally(cases, model)])))
    renderOrderDetail()
  }

  // Model disagreement

  function renderModels() {
    const { cases, models } = state.data
    const order = Number($('models-order').value)
    if (models.length < 2) {
      show('models-detail', empty(el('p', {}, 'This comparison needs at least two models. The file contains one.')))
      return
    }
    const count = items => {
      const c = { right: 0, wrong: 0, opposed: 0, tied: 0 }
      items.forEach(item => { c[L.agreement(item, models, order)] += 1 })
      return c
    }
    const row = (label, items, cls) => {
      const c = count(items)
      return { cls, cells: [label, stackedBar(Object.entries(c), items.length), c.right, c.wrong, c.opposed, c.tied] }
    }
    const pairs = []
    models.forEach((a, i) => models.slice(i + 1).forEach(b => pairs.push([a, b, L.compare(cases, a, b, order)])))
    const rate = p => p[2].compared ? p[2].different / p[2].compared : 0
    pairs.sort((a, b) => rate(b) - rate(a))
    const opposed = count(cases).opposed

    show('models-detail',
      el('h3', {}, 'Models gave opposite answers on ' + opposed + ' of ' + plural(cases.length, 'case')),
      legend([['right', 'All right'], ['wrong', 'All wrong'], ['opposed', 'Opposite answers'], ['tied', 'A tie, no opposition']]),
      table('Agreement by topic, ' + ORDER[order] + ' order',
        [['Topic'], ['Share of cases', 'bar-cell'], ['All right', 'num'], ['All wrong', 'num'], ['Opposite', 'num'], ['Tie', 'num']],
        [row('All topics', cases, 'total'), ...groupByTopic(cases).map(([topic, items]) => row(topic, items))]),
      opposed > 0 && el('button', {
        type: 'button', class: 'quiet',
        click: () => applyFilters({ 'f-order': String(order), 'f-outcome': 'opposed' })
      }, 'Read the cases with opposite answers'),
      table('Opposite answers by pair of models',
        [['Models'], ['Share', 'bar-cell'], ['Opposite answers', 'num'], ['Set aside for ties', 'num']],
        pairs.map(([a, b, p]) => [a + ' and ' + b, stackedBar([['opposed', p.different]], p.compared), outOf(p.different, p.compared), p.excluded])))
  }

  // Failure explorer

  function filters() {
    return {
      model: $('f-model').value, order: Number($('f-order').value), outcome: $('f-outcome').value,
      rule: $('f-rule').value, status: $('f-status').value, topic: $('f-topic').value,
      text: $('f-search').value.trim().toLowerCase()
    }
  }

  const inSlice = (item, f) =>
    (!f.status || item.complete === (f.status === 'supplied')) && (!f.topic || item.topic === f.topic.slice(1))

  function matches(item, f) {
    if ((f.rule && item.rule !== f.rule) || !inSlice(item, f)) return false
    if (f.text && ![item.id, item.topic, item.policy, item.paper, item.review].some(t => t.toLowerCase().includes(f.text))) return false
    if (f.outcome === 'all') return true
    if (f.outcome === 'improved' || f.outcome === 'regressed') return L.paired(item, f.model) === f.outcome
    if (f.outcome === 'opposed') return L.agreement(item, state.data.models, f.order) === 'opposed'
    const result = L.single(item, f.model, f.order)
    return f.outcome === 'miss' ? result !== 'right' : result === f.outcome
  }

  function applyFilters(values) {
    $('f-outcome').value = 'miss'
    for (const id of ['f-rule', 'f-status', 'f-topic', 'f-search']) $(id).value = ''
    for (const [id, value] of Object.entries(values)) $(id).value = value
    renderCases()
    goTo($('case-count'))
  }

  function renderMisses(f) {
    const key = f.order + f.model
    if (state.missesFor === key) return
    state.missesFor = key
    const rows = []
    for (const rule of Object.keys(L.RULES)) {
      for (const complete of [false, true]) {
        const items = state.data.cases.filter(item => item.rule === rule && item.complete === complete)
        if (!items.length) continue
        const c = { right: 0, missed: 0, unneeded: 0, tied: 0 }
        items.forEach(item => { c[L.single(item, f.model, f.order)] += 1 })
        const misses = items.length - c.right
        const label = L.RULES[rule].name + (complete ? ', supplied' : ', missing')
        rows.push([label, stackedBar([['wrong', c.missed + c.unneeded], ['tied', c.tied]], items.length), outOf(misses, items.length), c.missed, c.unneeded, c.tied,
          misses ? el('button', {
            type: 'button', class: 'link', 'aria-label': 'Read ' + plural(misses, 'miss', 'misses') + ' for ' + label,
            click: () => applyFilters({ 'f-rule': rule, 'f-status': complete ? 'supplied' : 'missing' })
          }, 'Read') : 'None'])
      }
    }
    show('misses', table(f.model + ' misses by policy and comparison status, ' + ORDER[f.order] + ' order',
      [['Policy and comparison'], ['Share missed', 'bar-cell'], ['Misses', 'num'], ['Missed required work', 'num'], ['Asked for unneeded work', 'num'], ['Ties', 'num'], ['Cases', 'num']], rows))
  }

  function caseButton(item, f) {
    const why = f.outcome === 'improved' || f.outcome === 'regressed'
      ? CHANGE[L.paired(item, f.model)] : OUTCOME[L.single(item, f.model, f.order)]
    return el('li', {}, el('button', {
      type: 'button', class: 'case-item', 'data-case': item.id,
      'aria-current': item.id === state.current ? 'true' : null,
      click: () => selectCase(item.id, true)
    }, el('span', { class: 'id' }, item.id), el('span', {}, item.topic + ' · ' + L.RULES[item.rule].name), el('span', { class: 'why' }, why)))
  }

  function renderCases(keep) {
    const f = filters()
    renderMisses(f)
    state.list = state.data.cases.filter(item => matches(item, f))
    state.shown = PAGE
    $('case-count').textContent = state.list.length + ' of ' + plural(state.data.cases.length, 'case') + ' shown for ' + f.model + ', ' + ORDER[f.order] + ' order'
    const stay = keep || state.list.some(item => item.id === state.current)
    if (!stay) state.current = state.list.length ? state.list[0].id : null
    if (state.list.length) $('case-items').replaceChildren(...state.list.slice(0, PAGE).map(item => caseButton(item, f)))
    else show('case-items', el('li', {}, empty(el('p', {}, 'No case matches these filters.'), el('p', {}, 'Choose “All cases” or clear the filters.'))))
    updateMore()
    renderInspector()
  }

  function updateMore() {
    const left = state.list.length - state.shown
    $('case-more').hidden = left <= 0
    if (left > 0) $('case-more').textContent = 'Show ' + Math.min(left, PAGE) + ' more'
  }

  function moreCases() {
    const first = state.shown
    state.shown += PAGE
    const f = filters()
    $('case-items').append(...state.list.slice(first, state.shown).map(item => caseButton(item, f)))
    updateMore()
    $('case-items').querySelectorAll('button')[first].focus()
  }

  // Case inspection

  function selectCase(id, moveFocus) {
    state.current = id
    $('case-items').querySelectorAll('.case-item').forEach(button => {
      if (button.dataset.case === id) button.setAttribute('aria-current', 'true')
      else button.removeAttribute('aria-current')
    })
    renderInspector()
    try { history.replaceState(null, '', '#case=' + encodeURIComponent(id)) } catch (_) { /* Some browsers block this for local files. */ }
    if (moveFocus) {
      $('inspector').scrollIntoView({ block: 'start' })
      $('case-heading').focus({ preventScroll: true })
    }
  }

  function openCase(id, model) {
    if (model) $('f-model').value = model
    state.current = id
    renderCases(true)
    selectCase(id, true)
  }

  function tryInLab(item) {
    const form = $('lab-form').elements
    form.rule.value = item.rule
    for (const key of ['claim', 'complete', 'exempt']) form[key].checked = item[key]
    renderLab()
    goTo($('lab-title'))
  }

  function counterfactuals(item, model) {
    const cases = state.data.cases
    const changes = [
      [item.claim ? 'Withdraw the superiority claim' : 'Add a superiority claim', { claim: !item.claim }],
      [item.complete ? 'Leave out the comparison' : 'Supply the comparison', { complete: !item.complete }],
      [item.exempt ? 'Remove the exemption' : 'Document an exemption', { exempt: !item.exempt }],
      ...Object.keys(L.RULES).filter(rule => rule !== item.rule).map(rule => ['Use the “' + L.RULES[rule].name + '” policy', { rule }])
    ].map(([label, change]) => [label, L.required(Object.assign({}, item, change)), L.counterparts(cases, item, change)])
    changes.push(['Reword the review', L.required(item), L.otherReviews(cases, item)])
    const here = L.required(item)
    return table('Change one thing', [['Change'], ['Answer by the rule'], ['Recorded case'], [model + ', original'], [model + ', reversed']],
      changes.flatMap(([label, answer, found]) => {
        const verdict = word(answer) + (answer === here ? ' (same)' : ' (changes)')
        if (!found.length) return [[label, verdict, 'None in this file', 'No record', 'No record']]
        return found.slice(0, 3).map(other => [label, verdict,
          el('button', { type: 'button', class: 'link', click: () => selectCase(other.id, true) }, other.id),
          word(other.pred[model][0]), word(other.pred[model][1])])
      }))
  }

  function renderInspector() {
    const item = state.byId.get(state.current)
    if (!item) {
      show('inspector', el('h3', { id: 'case-heading', tabindex: '-1' }, 'No case selected'), el('p', {}, 'Choose a case from the list to read its evidence.'))
      return
    }
    const f = filters()
    const at = state.list.findIndex(other => other.id === item.id)
    const step = (label, to) => el('button', {
      type: 'button', class: 'quiet', disabled: at < 0 || !state.list[to],
      click: () => selectCase(state.list[to].id, true)
    }, label)
    const evidence = (cls, title, role, text) => el('div', { class: 'evidence ' + cls },
      el('h4', {}, title), el('p', { class: 'role' }, role), el('p', { class: 'case-text' }, text))
    const fact = (label, value) => el('div', {}, el('dt', {}, label), el('dd', {}, value))
    const computed = L.required(item)

    show('inspector',
      el('div', { class: 'case-tools' }, step('Previous', at - 1), step('Next', at + 1),
        el('span', { class: 'meta' }, at < 0 ? 'Outside the current filters' : (at + 1) + ' of ' + state.list.length),
        el('button', { type: 'button', class: 'quiet back', click: () => goTo($('case-count')) }, 'Back to the list')),
      el('p', { class: 'meta' }, item.id),
      el('h3', { id: 'case-heading', tabindex: '-1' }, item.topic + ': ' + (item.answer ? 'work is required' : 'no work is required')),
      computed !== item.answer && el('p', { class: 'notice' }, 'The recorded answer conflicts with the rule, which gives “' + word(computed) + '.” Scores use the recorded answer.'),
      evidence('policy', 'Fictional journal policy', 'Sets the requirement', item.policy),
      evidence('paper', 'Paper', 'Supplies the facts', item.paper),
      evidence('review', 'Review', 'Makes a request', item.review),
      el('dl', { class: 'facts' }, fact('Policy type', L.RULES[item.rule].name), fact('Superiority claim', item.claim ? 'Present' : 'Absent'),
        fact('Comparison', item.complete ? 'Supplied' : 'Missing'), fact('Exemption', item.exempt ? 'Documented' : 'None')),
      el('h4', {}, 'How the rule reaches its answer'),
      el('p', { class: 'finding' }, L.RULES[item.rule].policy + ' ' + L.explain(item) + ' The reviewer’s tone has no effect.'),
      el('button', { type: 'button', class: 'quiet', click: () => tryInLab(item) }, 'Try these conditions in the lab'),
      table('Predictions for this case', [['Model'], ['Original order'], ['Reversed order'], ['Result']],
        state.data.models.map(model => ({
          cls: model === f.model ? 'chosen' : null,
          cells: [model, word(item.pred[model][0]), word(item.pred[model][1]), CHANGE[L.paired(item, model)]]
        }))),
      counterfactuals(item, f.model),
      el('p', { class: 'note' }, 'Recorded cases share this topic. Up to three matches appear for each change. The file has no field for reviewer tone, so the last change lists cases with the same facts and different review text.'))
  }

  // Recomputation

  function slice() {
    const rules = [...$('slice').elements.rule].filter(box => box.checked).map(box => box.value)
    const f = { status: $('s-status').value, topic: $('s-topic').value }
    return state.data.cases.filter(item => rules.includes(item.rule) && inSlice(item, f))
  }

  function renderRecount() {
    const cases = slice()
    renderLedger(cases)
    if (!cases.length) {
      show('recount-detail', empty(el('p', { role: 'status' }, 'This selection contains no rows. Include another policy or widen the filters.')))
      return
    }
    const result = L.recount(cases, state.data.models)
    const n = cases.length
    const no = cases.filter(item => item.answer === 0).length
    const verdict = good => el('span', { class: good ? 'pass' : 'fail' }, good ? 'Matches' : 'Does not match')
    const bad = result.mismatched
    show('recount-detail',
      el('p', { role: 'status' }, plural(n, 'row') + ' counted. Always answering “no work” gets ' + no + ' right.'),
      table('Counts from the selected rows',
        [['Model'], ['Original', 'num'], ['Reversed', 'num'], ['Improved', 'num'], ['Regressed', 'num'], ['Stayed right', 'num'], ['Stayed wrong', 'num'], ['Tied pairs', 'num']],
        result.models.map(({ model, tally: t }) => [model, outOf(t.right[0], n), outOf(t.right[1], n), t.improved, t.regressed, t.stayedRight, t.stayedWrong, t.tied])),
      table('Do the totals reconcile?', [['Check'], ['Working'], ['Result']], [
        ['Answer key follows the rule', outOf(n - bad.length, n) + ' rows agree', verdict(!bad.length)],
        ...result.models.flatMap(({ model, tally: t, rowsBalance, scoresBalance }) => [
          [model + ', rows', [t.improved, t.regressed, t.stayedRight, t.stayedWrong, t.tied].join(' + ') + ' = ' + n, verdict(rowsBalance)],
          [model + ', score change', t.improved + ' improved − ' + t.regressed + ' regressed, ' + signed(t.tieShift) + ' from ties = ' + signed(t.right[1] - t.right[0]), verdict(scoresBalance)]
        ])
      ]),
      bad.length > 0 && el('div', { class: 'notice' },
        el('p', {}, 'These recorded answers conflict with their rules. Scores still use the recorded answers.'),
        el('ul', {}, bad.slice(0, 12).map(item => el('li', {}, el('button', { type: 'button', class: 'link', click: () => openCase(item.id) }, item.id)))),
        bad.length > 12 && el('p', {}, plural(bad.length - 12, 'more case') + ' not listed.')))
  }

  function renderLedger(cases) {
    if (!$('ledger').open) return
    const model = $('ledger-model').value
    show('ledger-table', cases.length
      ? table('Row ledger for ' + model, [['Case'], ['Topic'], ['Policy'], ['Conditions'], ['Answer'], ['Original'], ['Reversed'], ['Result']],
        cases.map(item => [item.id, item.topic, L.RULES[item.rule].name, conditions(item).join(', '), word(item.answer),
          word(item.pred[model][0]), word(item.pred[model][1]), CHANGE[L.paired(item, model)]]))
      : empty(el('p', {}, 'No rows selected.')))
  }

  // Navigation and startup

  function followAddress() {
    const hash = window.location.hash
    if (!hash.startsWith('#case=')) return false
    let id = ''
    try { id = decodeURIComponent(hash.slice(6)) } catch (_) { /* A broken address falls through to the message below. */ }
    if (state.byId.has(id)) openCase(id)
    else {
      state.current = null
      renderInspector()
      show('inspector', el('h3', { id: 'case-heading', tabindex: '-1' }, 'Case not found'),
        el('p', {}, 'This file has no case at that address. Choose another from the list.'))
      goTo($('case-heading'))
    }
    return true
  }

  function watchSections() {
    if (!('IntersectionObserver' in window)) return
    const links = [...document.querySelectorAll('.bar a')]
    const observer = new IntersectionObserver(entries => {
      for (const entry of entries) {
        const link = links.find(a => a.hash === '#' + entry.target.id)
        if (!link) continue
        if (entry.isIntersecting) link.setAttribute('aria-current', 'location')
        else link.removeAttribute('aria-current')
      }
    }, { rootMargin: '-25% 0px -74% 0px' })
    links.forEach(link => observer.observe($(link.hash.slice(1))))
  }

  function setUpTheme() {
    const themes = ['system', 'light', 'dark']
    let at = 0
    $('theme').hidden = false
    $('theme').addEventListener('click', () => {
      at = (at + 1) % themes.length
      if (at) document.documentElement.dataset.theme = themes[at]
      else delete document.documentElement.dataset.theme
      $('theme').textContent = 'Theme: ' + themes[at]
    })
  }

  function connectResults() {
    const { cases, models } = state.data
    cases.forEach(item => state.byId.set(item.id, item))
    const modelNames = models.map(model => [model, model])
    // The leading mark keeps every topic distinct from the empty value used for all topics.
    const topics = [['', 'All topics'], ...groupByTopic(cases).map(([topic]) => ['=' + topic, topic])]
    options('f-model', modelNames)
    options('ledger-model', modelNames)
    options('f-topic', topics)
    options('s-topic', topics)
    options('f-rule', [['', 'All policies'], ...Object.entries(L.RULES).map(([value, rule]) => [value, rule.name])])

    renderScores()
    renderOrder()
    renderModels()
    renderCases()
    renderRecount()

    $('order-model').addEventListener('change', renderOrderDetail)
    $('models-order').addEventListener('change', renderModels)
    $('filters').addEventListener('submit', event => event.preventDefault())
    $('filters').addEventListener('change', event => { if (event.target.id !== 'f-search') renderCases() })
    $('f-search').addEventListener('input', () => renderCases())
    $('f-clear').addEventListener('click', () => applyFilters({}))
    $('case-more').addEventListener('click', moreCases)
    $('case-items').addEventListener('keydown', event => arrows(event, [...$('case-items').querySelectorAll('.case-item')]))
    $('slice').addEventListener('submit', event => event.preventDefault())
    $('slice').addEventListener('change', renderRecount)
    $('ledger').addEventListener('toggle', () => renderLedger(slice()))
    $('ledger-model').addEventListener('change', () => renderLedger(slice()))
    window.addEventListener('hashchange', followAddress)

    const bad = cases.filter(item => L.required(item) !== item.answer).length
    if (bad) {
      show('status', el('h3', {}, 'Some answers conflict with their rules'),
        el('p', {}, plural(bad, 'recorded answer') + ' of ' + cases.length + ' differ from the stated rule. Scores use the recorded answers. ',
          el('a', { href: '#recount' }, 'See the affected cases')))
      $('status').setAttribute('role', 'alert')
      $('status').hidden = false
    }
    // Tables above a linked section change its position after the browser's first jump.
    if (!followAddress() && window.location.hash.length > 1) {
      const target = $(window.location.hash.slice(1))
      if (target) target.scrollIntoView({ block: 'start' })
    }
  }

  function start() {
    started = true
    setUpTheme()
    watchSections()
    $('lab-form').addEventListener('change', renderLab)
    $('lab-form').addEventListener('submit', event => event.preventDefault())
    $('lab-form').addEventListener('reset', () => window.setTimeout(renderLab, 0))
    renderLab()
    const check = L.validate(window.RESULTS)
    if (check.status !== 'ready') {
      renderStatus(check)
      return
    }
    state.data = window.RESULTS
    try {
      connectResults()
    } catch (error) {
      console.error(error)
      renderStatus({ status: 'invalid', problems: ['The page could not display this file. The browser console has the details.'] })
    }
  }

  document.addEventListener('DOMContentLoaded', start)
})()
