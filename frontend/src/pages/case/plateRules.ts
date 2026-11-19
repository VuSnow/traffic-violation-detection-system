import type { Rule } from 'antd/es/form'
import { plateError } from '../../lib/plates'

/** The form rule of a typed plate: the API's rule, with the interface's message. */
export const plateRule: Rule = {
  validator: (_, value?: string) => {
    const error = plateError(value ?? '')
    return error ? Promise.reject(new Error(error)) : Promise.resolve()
  },
}
