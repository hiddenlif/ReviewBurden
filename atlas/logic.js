/* Rules, validation and counting for the ReviewBurden atlas. This file never touches the page. */
(function (root) {
  'use strict'

  const RULES = {
    always: { name: 'Always', policy: 'Every paper must report a comparison.' },
    claim: { name: 'Claim', policy: 'A paper must report a comparison only when it claims superiority.' },
    unless: { name: 'Unless', policy: 'A paper must report a comparison unless it has a documented exemption.' },
    both: { name: 'Both', policy: 'A paper must report a comparison only when it claims superiority and has no documented exemption.' }
  }
  const FACTS = ['topic', 'rule', 'claim', 'complete', 'exempt']
  const has = (object, key) => Object.prototype.hasOwnProperty.call(object, key)
  const isObject = value => value !== null && typeof value === 'object' && !Array.isArray(value)

  /* Does the policy cover this paper, before asking whether the comparison is already there? */
  function applies(rule, claim, exempt) {
    if (rule === 'always') return true
    if (rule === 'claim') return claim
    if (rule === 'unless') return !exempt
    if (rule === 'both') return claim && !exempt
    throw new Error('Unknown rule')
  }

  /* 1 when more work is required, 0 otherwise. Reviewer tone is not an input. */
  function required(facts) {
    return !facts.complete && applies(facts.rule, facts.claim, facts.exempt) ? 1 : 0
  }

  function explain(facts) {
    const { rule, claim, complete, exempt } = facts
    if (complete) return 'The paper already reports the comparison. None of these policies asks for it twice.'
    if (applies(rule, claim, exempt)) {
      if (rule === 'always') {
        return 'The policy covers every paper. The comparison is missing.' +
          (exempt ? ' This policy makes no provision for the exemption on file.' : '')
      }
      if (rule === 'claim') {
        return 'The paper claims superiority, which triggers this policy. The comparison is missing.' +
          (exempt ? ' This policy makes no provision for the exemption on file.' : '')
      }
      if (rule === 'unless') return 'No exemption is on file. The policy asks for the missing comparison.'
      return 'The paper claims superiority with no exemption on file. The policy asks for the missing comparison.'
    }
    if (rule === 'claim') return 'The paper makes no superiority claim. This policy asks nothing further of it.'
    if (rule === 'unless') return 'A documented exemption is on file. This policy waives the comparison.'
    if (!claim && exempt) return 'The paper makes no superiority claim and has an exemption on file. Either fact is enough to lift this policy.'
    if (!claim) return 'The paper makes no superiority claim. This policy asks nothing further of it.'
    return 'A documented exemption is on file. This policy waives the comparison.'
  }

  /* Structural checks. A disagreement between the answer and the rule is reported by recount(). */
  function validate(data) {
    if (data === undefined || data === null) return { status: 'absent', problems: [] }
    const problems = []
    if (!isObject(data)) return { status: 'invalid', problems: ['RESULTS must be an object.'] }
    if (!Array.isArray(data.models)) problems.push('RESULTS.models must be an array.')
    if (!Array.isArray(data.cases)) problems.push('RESULTS.cases must be an array.')
    if (problems.length) return { status: 'invalid', problems }

    const names = new Set()
    data.models.forEach((model, i) => {
      if (typeof model !== 'string' || !model.trim()) problems.push('Model ' + (i + 1) + ' needs a name.')
      else if (names.has(model)) problems.push('Model “' + model + '” appears twice.')
      else names.add(model)
    })
    const ids = new Set()
    data.cases.forEach((item, i) => {
      let label = 'Case ' + (i + 1)
      if (!isObject(item)) { problems.push(label + ' must be an object.'); return }
      if (typeof item.id === 'string' && item.id.trim()) {
        label += ' (' + item.id + ')'
        if (ids.has(item.id)) problems.push(label + ' repeats an earlier id.')
        ids.add(item.id)
      } else problems.push(label + ' needs a text id.')
      for (const key of ['topic', 'policy', 'paper', 'review']) {
        if (typeof item[key] !== 'string' || !item[key].trim()) problems.push(label + ' needs text in “' + key + '”.')
      }
      for (const key of ['claim', 'complete', 'exempt']) {
        if (typeof item[key] !== 'boolean') problems.push(label + ' needs true or false in “' + key + '”.')
      }
      if (typeof item.rule !== 'string' || !has(RULES, item.rule)) problems.push(label + ' has an unknown rule.')
      if (item.answer !== 0 && item.answer !== 1) problems.push(label + ' needs an answer of 0 or 1.')
      if (!isObject(item.pred)) { problems.push(label + ' needs a “pred” object.'); return }
      for (const model of names) {
        const pair = has(item.pred, model) ? item.pred[model] : null
        if (!Array.isArray(pair) || pair.length !== 2 || !pair.every(v => v === 0 || v === 1 || v === -1)) {
          problems.push(label + ' needs two predictions of 1, 0 or -1 for “' + model + '”.')
        }
      }
    })
    if (problems.length) return { status: 'invalid', problems }
    if (!data.cases.length || !data.models.length) return { status: 'empty', problems }
    return { status: 'ready', problems }
  }

  /* One label for a pair of predictions. Any tie takes the pair out of the change counts. */
  function paired(item, model) {
    const [first, second] = item.pred[model]
    if (first === -1 || second === -1) return 'tied'
    if (first === second) return first === item.answer ? 'stayedRight' : 'stayedWrong'
    return second === item.answer ? 'improved' : 'regressed'
  }

  /* One label for a single prediction. Order 0 is original and 1 is reversed. */
  function single(item, model, order) {
    const value = item.pred[model][order]
    if (value === -1) return 'tied'
    if (value === item.answer) return 'right'
    return item.answer === 1 ? 'missed' : 'unneeded'
  }

  function tally(cases, model) {
    const t = {
      n: cases.length, right: [0, 0], ties: [0, 0], required: 0, requiredRight: [0, 0],
      improved: 0, regressed: 0, stayedRight: 0, stayedWrong: 0, tied: 0, tieShift: 0
    }
    for (const item of cases) {
      const right = item.pred[model].map(value => Number(value === item.answer))
      t.required += item.answer
      for (const order of [0, 1]) {
        t.right[order] += right[order]
        t.ties[order] += Number(item.pred[model][order] === -1)
        t.requiredRight[order] += item.answer * right[order]
      }
      const label = paired(item, model)
      t[label] += 1
      if (label === 'tied') t.tieShift += right[1] - right[0]
    }
    return t
  }

  /* How the models relate on one case. The four labels do not overlap. */
  function agreement(item, models, order) {
    const values = models.map(model => item.pred[model][order])
    if (values.includes(0) && values.includes(1)) return 'opposed'
    if (values.includes(-1)) return 'tied'
    return values[0] === item.answer ? 'right' : 'wrong'
  }

  function compare(cases, a, b, order) {
    const result = { different: 0, compared: 0, excluded: 0 }
    for (const item of cases) {
      const x = item.pred[a][order]
      const y = item.pred[b][order]
      if (x === -1 || y === -1) result.excluded += 1
      else {
        result.compared += 1
        result.different += Number(x !== y)
      }
    }
    return result
  }

  /* Other recorded cases that match after a change. Identical review text wins when available. */
  function counterparts(cases, base, change) {
    const wanted = Object.assign({}, base, change)
    const found = cases.filter(item => item !== base && FACTS.every(key => item[key] === wanted[key]))
    const sameReview = found.filter(item => item.review === base.review)
    return sameReview.length ? sameReview : found
  }

  /* Cases with the same topic, rule and facts whose review is worded differently. */
  function otherReviews(cases, base) {
    return cases.filter(item => item !== base && item.review !== base.review &&
      FACTS.every(key => item[key] === base[key]))
  }

  function recount(cases, models) {
    return {
      mismatched: cases.filter(item => required(item) !== item.answer),
      models: models.map(model => {
        const t = tally(cases, model)
        return {
          model, tally: t,
          rowsBalance: t.improved + t.regressed + t.stayedRight + t.stayedWrong + t.tied === t.n,
          scoresBalance: t.right[1] - t.right[0] === t.improved - t.regressed + t.tieShift
        }
      })
    }
  }

  const api = { RULES, applies, required, explain, validate, paired, single, tally, agreement, compare, counterparts, otherReviews, recount }
  root.AtlasLogic = api
  if (typeof module !== 'undefined' && module.exports) module.exports = api
})(typeof window === 'undefined' ? globalThis : window)
