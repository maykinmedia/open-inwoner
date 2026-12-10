import { WebComponentDefinition } from '@react/lib/web-component';
import type { IChatDialogProps } from './ChatDialog';

export const CHATDIALOG_DEFINITION: WebComponentDefinition<
  'oip-chat-dialog',
  IChatDialogProps
> = {
  tagName: 'oip-chat-dialog',
  propNames: [
    'gesprek',
    'jsonScriptId',
    'headingLevel',
    'formAction',
    'formTarget',
    'csrfToken',
    'accept',
    'formError',
    'formValue',
  ],
  options: { shadow: false, i18n: true },
  importer: () => import('./ChatDialog'),
};
