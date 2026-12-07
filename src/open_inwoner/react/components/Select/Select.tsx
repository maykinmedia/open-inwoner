import {
  Select,
  SelectOption,
  type SelectProps,
} from '@utrecht/component-library-react/dist';
import { usePropsOrScriptData } from '@react/lib/json';
import { AnyComponent as AC } from 'preact';
import clsx from 'clsx';
import './Select.scss';

export interface SelectOptionItem {
  value: string;
  label: string;
}

export interface ISelectProps extends SelectProps {
  options?: SelectOptionItem[];
  optionsId?: string;
  name?: string;
  required?: boolean;
  disabled?: boolean;
}

const SelectField: AC<ISelectProps> = ({
  options,
  optionsId,
  name,
  required = false,
  disabled = false,
  className,
  ...props
}) => {
  const data = usePropsOrScriptData<SelectOptionItem[]>(options, optionsId);

  if (!data?.length) return <></>;

  return (
    <Select
      className={clsx('oip-select', className)}
      name={name}
      required={required}
      disabled={disabled}
      {...props}
    >
      {data.map(({ value, label }) => (
        <SelectOption key={value} value={value}>
          {label}
        </SelectOption>
      ))}
    </Select>
  );
};

export default SelectField;
