// A choice between two or three options, drawn as a pill. It is a real radio group, so arrow keys work.
import type { LucideIcon } from 'lucide-react'

import { Icon } from './Icon'

type Option<T extends string> = { value: T; label: string; icon?: LucideIcon }

type Props<T extends string> = {
  legend: string
  name: string
  value: T
  options: Option<T>[]
  onChange: (value: T) => void
}

export function SegmentedControl<T extends string>({ legend, name, value, options, onChange }: Props<T>) {
  return (
    <fieldset className="segmented">
      <legend className="sr-only">{legend}</legend>
      {options.map((option) => (
        <label key={option.value} className="segmented__option">
          <input
            className="segmented__input"
            type="radio"
            name={name}
            value={option.value}
            checked={value === option.value}
            onChange={() => onChange(option.value)}
          />
          <span className="segmented__label">
            {option.icon ? <Icon icon={option.icon} size={18} /> : null}
            {option.label}
          </span>
        </label>
      ))}
    </fieldset>
  )
}
