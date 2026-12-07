// import clsx from 'clsx';
// import {
//   AnyComponent as AC,
//   ButtonHTMLAttributes,
//   MouseEventHandler,
// } from 'preact';
// import './Button.scss';

// export type ButtonProps = {
//   text?: string;
//   handleClick?: MouseEventHandler<HTMLButtonElement>;
//   variant: 'primary' | 'secondary';
//   transparent?: boolean;
//   className?: string;
//   iconSize?: 'md' | 'lg';
//   underline?: 'none' | 'hover';
//   fullWidth?: boolean;
// } & ButtonHTMLAttributes;

// const Button: AC<ButtonProps> = ({
//   text,
//   handleClick,
//   title,
//   variant = 'primary',
//   children,
//   transparent,
//   type = 'button',
//   className,
//   iconSize,
//   underline = 'none',
//   disabled,
//   fullWidth = false,
//   ...props
// }) => {
//   return (
//     <button
//       {...props}
//       type={type}
//       className={clsx(
//         'button',
//         `button--${variant}`,
//         {
//           ['button--transparent']: transparent,
//           ['button--fullwidth']: fullWidth,
//           ['button--disabled']: disabled,
//           ['button--textless']: !text,
//           ['button--icon']: !text,
//           ['button--icon-lg']: iconSize == 'lg',
//           ['button--no-underline']: underline === 'none',
//         },
//         className
//       )}
//       onClick={handleClick}
//       title={title || text}
//       aria-label={text || title}
//       disabled={disabled}
//     >
//       {text ? <span class="button__inner-text">{text}</span> : children}
//     </button>
//   );
// };

// export default Button;

import { Button } from '@nl-design-system-candidate/button-react/css';
import clsx from 'clsx';
import {
  AnyComponent as AC,
  ButtonHTMLAttributes,
  ComponentChildren,
  MouseEventHandler,
} from 'preact';
import './Button.scss';

export type ButtonProps = {
  label?: string;
  handleClick?: MouseEventHandler<HTMLButtonElement>;
  purpose?: 'primary' | 'secondary' | 'subtle';
  hint?: 'positive' | 'negative';
  disabled?: boolean;
  iconOnly?: boolean;
  iconStart?: ComponentChildren;
  iconEnd?: ComponentChildren;
  className?: string;
  iconSize?: 'md' | 'lg';
  underline?: 'none' | 'hover';
  fullWidth?: boolean;
} & ButtonHTMLAttributes;

const NLButton: AC<ButtonProps> = ({
  label,
  handleClick,
  purpose = 'primary',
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
  return (
    <Button
      {...props}
      type={type}
      purpose={purpose}
      hint={hint}
      disabled={disabled}
      iconOnly={iconOnly}
      iconStart={iconStart}
      iconEnd={iconEnd}
      onClick={disabled ? undefined : handleClick}
      className={clsx(
        {
          ['nl-button--fullwidth']: fullWidth,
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
