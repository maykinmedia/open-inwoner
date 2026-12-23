import { WebComponentDefinition } from '@react/lib/web-component';
import type { IFileInputProps } from './FileInput';

export const FILE_INPUT_DEFINITION: WebComponentDefinition<
  'oip-file-input',
  IFileInputProps
> = {
  tagName: 'oip-file-input',
  propNames: ['name', 'accept', 'multiple', 'required', 'disabled'],
  options: { shadow: false },
  importer: () => import('./FileInput'),
};
