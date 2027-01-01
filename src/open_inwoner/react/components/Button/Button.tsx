import { Button } from '@nl-design-system-candidate/button-react';
import clsx from 'clsx';
import {
  AnyComponent as AC,
  ButtonHTMLAttributes,
  ComponentChildren,
  MouseEventHandler,
} from 'preact';
import MaterialIcon from '../MaterialIcon/MaterialIcon';
import './Button.scss';

export type ButtonProps = {
  label?: string;
  handleClick?: MouseEventHandler<HTMLButtonElement>;
  purpose?: 'primary' | 'secondary' | 'subtle';
  hint?: 'positive' | 'negative';
  disabled?: boolean | string;
  iconOnly?: boolean | string;
  iconStart?: ComponentChildren;
  iconEnd?: ComponentChildren;
  className?: string;
  iconSize?: 'md' | 'lg';
  underline?: 'none' | 'hover';
  fullWidth?: boolean | string;
} & ButtonHTMLAttributes;

const toIcon = (icon?: ComponentChildren) =>
  typeof icon === 'string' ? <MaterialIcon name={icon} /> : icon;

const toBoolean = (value?: boolean | string) =>
  value === true || value === '' || value === 'true';

const NLButton: AC<ButtonProps> = ({
  label,
  handleClick,
  purpose,
  hint,
  children,
  type = 'button',
  className,
  iconOnly = false,
  iconStart,
  iconEnd,
  iconSize,
  underline = 'none',
  disabled = false,
  fullWidth = false,
  ...props
}) => {
  const isSubmit = type === 'submit';
  const isDisabled = toBoolean(disabled);

  return (
    <Button
      {...props}
      type={type}
      purpose={purpose!}
      hint={hint}
      {...(isSubmit ? { htmlDisabled: isDisabled } : { disabled: isDisabled })}
      iconOnly={toBoolean(iconOnly)}
      iconStart={toIcon(iconStart)}
      iconEnd={toIcon(iconEnd)}
      onClick={isDisabled ? undefined : handleClick}
      className={clsx(
        {
          ['nl-button--fullwidth']: toBoolean(fullWidth),
          ['nl-button--icon-lg']: iconSize === 'lg',
          ['nl-button--underline-hover']: underline === 'hover',
        },
        className
      )}
    >
      {label ?? children}
    </Button>
  );
};

export default NLButton;
