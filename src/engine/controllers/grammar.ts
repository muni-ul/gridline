/** A bounded, side-effect-free Boolean language for the rule table. */
export type Context = {
  demand: boolean
  emergency: boolean
  clear: boolean
  current: number
  opposing: number
  elapsed: number
  min: number
  max: number
}

export type Predicate = (input: Context) => boolean
export type Integer = 'current' | 'opposing' | 'elapsed' | 'min' | 'max' | number
type Comparison = '<' | '<=' | '==' | '!=' | '>' | '>='
export type Expression =
  | { kind: 'bit'; value: 'demand' | 'emergency' | 'clear' | boolean }
  | { kind: 'not'; term: Expression }
  | { kind: 'and' | 'or'; terms: Expression[] }
  | { kind: 'compare'; lhs: Integer; operator: Comparison; rhs: Integer }

/** Boolean precedence from strongest to weakest: !, &&, ||. */
export function parseExpression(source: string): Expression {
  if (typeof source !== 'string' || source.length > 160)
    throw new Error('Use at most 160 characters.')
  const words = source.match(/[A-Za-z_]\w*|\d+|&&|\|\||>=|<=|==|!=|\S/g) ?? []
  if (words.length === 0 || words.length > 64) throw new Error('Use between 1 and 64 tokens.')
  let index = 0
  const accept = (word: string) => {
    if (words[index] !== word) return false
    index += 1
    return true
  }

  function integer(): Integer {
    const word = words[index++]
    if (
      word === 'current' ||
      word === 'opposing' ||
      word === 'elapsed' ||
      word === 'min' ||
      word === 'max'
    )
      return word
    if (/^(0|[1-9][0-9]{0,2})$/.test(word)) {
      return Number(word)
    }
    throw new Error('Expected current, opposing, elapsed, min, max or an integer from 0 to 999.')
  }

  function factor(): Expression {
    if (accept('!')) {
      const inner = factor()
      return { kind: 'not', term: inner }
    }
    if (accept('(')) {
      const inner = or()
      if (!accept(')')) throw new Error('Close the parenthesis.')
      return inner
    }
    if (accept('true')) return { kind: 'bit', value: true }
    if (accept('false')) return { kind: 'bit', value: false }
    const word = words[index]
    if (word === 'demand' || word === 'emergency' || word === 'clear') {
      index += 1
      return { kind: 'bit', value: word }
    }
    const lhs = integer()
    const operator = words[index++]
    if (
      operator !== '<' &&
      operator !== '<=' &&
      operator !== '>' &&
      operator !== '>=' &&
      operator !== '==' &&
      operator !== '!='
    )
      throw new Error('Use <, <=, ==, !=, >= or > between integer values.')
    return { kind: 'compare', lhs, operator, rhs: integer() }
  }

  function and(): Expression {
    const terms = [factor()]
    while (accept('&&')) terms.push(factor())
    return terms.length === 1 ? terms[0] : { kind: 'and', terms }
  }

  function or(): Expression {
    const terms = [and()]
    while (accept('||')) terms.push(and())
    return terms.length === 1 ? terms[0] : { kind: 'or', terms }
  }

  const predicate = or()
  if (index < words.length) throw new Error('Unexpected token “' + words[index] + '”.')
  return predicate
}

function integerValue(v: Integer, sample: Context) {
  return typeof v === 'number' ? v : sample[v]
}

function matches(expr: Expression, sample: Context): boolean {
  switch (expr.kind) {
    case 'bit':
      return typeof expr.value === 'boolean' ? expr.value : sample[expr.value]
    case 'not':
      return !matches(expr.term, sample)
    case 'and':
      return expr.terms.every((term) => matches(term, sample))
    case 'or':
      return expr.terms.some((term) => matches(term, sample))
    case 'compare': {
      const lhs = integerValue(expr.lhs, sample)
      const rhs = integerValue(expr.rhs, sample)
      switch (expr.operator) {
        case '<':
          return lhs < rhs
        case '<=':
          return lhs <= rhs
        case '>':
          return lhs > rhs
        case '>=':
          return lhs >= rhs
        case '==':
          return lhs === rhs
        case '!=':
          return lhs !== rhs
      }
    }
  }
}

export function parseRule(source: string): Predicate {
  const expression = parseExpression(source)
  return (input) => matches(expression, input)
}
