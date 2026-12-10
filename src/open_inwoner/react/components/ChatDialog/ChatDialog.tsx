import {
  ChatDialog as MijnServicesChatDialog,
  ChatDialogItem,
  ChatMessageForm,
  type ChatDialogHeadingLevel,
} from '@mijnservices/chat-dialog';
import type { ChatMessageAttachmentProps } from '@mijnservices/chat-message';
import { usePropsOrScriptData } from '@react/lib/json';
import { AnyComponent as AC } from 'preact';
import { useEffect, useRef } from 'preact/hooks';
import { FormattedMessage, useIntl, type IntlShape } from 'react-intl';
import ChatMessage from '../ChatMessage/ChatMessage';
import type { IChatMessageData } from '../ChatMessage/ChatMessage';
import type {
  GesprekAwaiting,
  GesprekStatus,
  IBijdrageWeergave,
  IBijlageWeergave,
  IGesprekWeergave,
} from './types';
import '@mijnservices/chat-dialog/index.css';
// TODO: remove this temporary css when design-token package is published to NPM!
import './ChatDialog.scss';

export interface IChatDialogProps {
  /** Gesprek as object (Storybook/tests) */
  gesprek?: IGesprekWeergave;
  /** Id of a <script type="application/json"> made by json_script */
  jsonScriptId?: string;
  /** Heading level of the title. Default 2 (h1 is the zaak title). */
  headingLevel?: ChatDialogHeadingLevel;
  /** URL for hx-post (hxpost_gesprek_reply_action). Without it: read-only. */
  formAction?: string;
  /** hx-target for the response. Default "#gesprek-detail". */
  formTarget?: string;
  /** Django CSRF token, sent as X-CSRFToken header */
  csrfToken?: string;
  /** Allowed file types, e.g. ".pdf,.png" */
  accept?: string;
  /** Errors from the Django form, after a failed post */
  formError?: string;
  /** Text the user typed, kept after a failed post */
  formValue?: string;
}

type HtmxWindow = Window & { htmx?: { process: (element: Element) => void } };

const LOCALE = 'nl-NL';
const TIME_ZONE = 'Europe/Amsterdam';

/** "2026-08-31T09:10:00+02:00" → "31-08-2026" */
export const formatDate = (iso: string): string =>
  new Intl.DateTimeFormat(LOCALE, {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    timeZone: TIME_ZONE,
  }).format(new Date(iso));

/** "2026-08-31T09:10:00+02:00" → "09:10" */
export const formatTime = (iso: string): string =>
  new Intl.DateTimeFormat(LOCALE, {
    hour: '2-digit',
    minute: '2-digit',
    timeZone: TIME_ZONE,
  }).format(new Date(iso));

/** 233472 → "228 kB" */
export const formatFileSize = (bytes: number | null): string | undefined => {
  if (bytes === null) return undefined;
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} kB`;
  const megabytes = bytes / (1024 * 1024);
  return `${megabytes.toLocaleString(LOCALE, { maximumFractionDigits: 1 })} MB`;
};

/** "wasmachine.png" → "png" */
export const getFileType = (filename: string | null): string | undefined => {
  if (!filename || !filename.includes('.')) return undefined;
  return filename.split('.').pop()?.toLowerCase();
};

/** Every non-empty line becomes a paragraph */
export const textToParagraphs = (text: string): string[] =>
  text
    .split(/\n+/)
    .map((line) => line.trim())
    .filter(Boolean);

/** Same text as templates/pages/cases/gesprekken/status.html */
export const getStatusText = (
  intl: IntlShape,
  status: GesprekStatus,
  awaiting: GesprekAwaiting | null
): string => {
  const statusText =
    status === 'closed'
      ? intl.formatMessage({
          id: 'chatdialog.status.closed',
          description: 'Status of a closed gesprek',
          defaultMessage: 'Afgesloten',
        })
      : intl.formatMessage({
          id: 'chatdialog.status.open',
          description: 'Status of an open gesprek',
          defaultMessage: 'Open',
        });

  if (awaiting === 'gemeente') {
    return intl.formatMessage(
      {
        id: 'chatdialog.status.awaitingGemeente',
        description: 'Status when the gemeente has to reply',
        defaultMessage: '{status}, wacht op reactie van de gemeente',
      },
      { status: statusText }
    );
  }
  if (awaiting === 'inwoner') {
    return intl.formatMessage(
      {
        id: 'chatdialog.status.awaitingInwoner',
        description: 'Status when the resident has to reply',
        defaultMessage: '{status}, wacht op uw reactie',
      },
      { status: statusText }
    );
  }
  return statusText;
};

const bijlageToAttachment = (
  intl: IntlShape,
  bijlage: IBijlageWeergave,
  sentAt: string
): ChatMessageAttachmentProps => ({
  fileName: bijlage.title,
  fileType: getFileType(bijlage.filename),
  fileSize: formatFileSize(bijlage.size),
  fileDate: formatDate(sentAt),
  href: bijlage.downloadUrl,
  label: intl.formatMessage({
    id: 'chatdialog.attachment.label',
    description: 'Screen reader text before the file name of an attachment',
    defaultMessage: 'Bijlage',
  }),
});

export const bijdrageToMessage = (
  intl: IntlShape,
  bijdrage: IBijdrageWeergave
): IChatMessageData => ({
  // TODO: no variant for automatic messages yet (isAutomatic)
  variant: bijdrage.verzender.isOwn ? 'resident' : 'organization',
  author: bijdrage.verzender.isOwn
    ? intl.formatMessage({
        id: 'chatdialog.author.own',
        description: 'Author name shown for messages from the resident',
        defaultMessage: 'Jij',
      })
    : bijdrage.verzender.name,
  dateTime: bijdrage.sentAt,
  time: `${formatDate(bijdrage.sentAt)} - ${formatTime(bijdrage.sentAt)}`,
  paragraphs: textToParagraphs(bijdrage.text),
  attachments: bijdrage.bijlagen.map((bijlage) =>
    bijlageToAttachment(intl, bijlage, bijdrage.sentAt)
  ),
});

const ChatDialog: AC<IChatDialogProps> = ({
  gesprek,
  jsonScriptId,
  headingLevel = 2,
  formAction,
  formTarget = '#gesprek-detail',
  csrfToken,
  accept,
  formError,
  formValue,
}) => {
  const intl = useIntl();
  const wrapperRef = useRef<HTMLDivElement>(null);
  const data = usePropsOrScriptData<IGesprekWeergave>(gesprek, jsonScriptId);
  const showForm = data?.status === 'open' && !!formAction;

  // htmx only knows about forms that exist when it scans the page,
  // so process the form after Preact has rendered it.
  useEffect(() => {
    if (!showForm || !wrapperRef.current) return;
    (window as HtmxWindow).htmx?.process(wrapperRef.current);
  }, [showForm, formAction]);

  if (!data) return <></>;

  const htmxAttributes = {
    'hx-post': formAction,
    'hx-target': formTarget,
    'hx-encoding': 'multipart/form-data',
    'hx-headers': JSON.stringify({ 'X-CSRFToken': csrfToken }),
  };

  return (
    <div ref={wrapperRef}>
      <MijnServicesChatDialog
        title={data.onderwerp}
        headingLevel={headingLevel}
        meta={
          <>
            <FormattedMessage
              id="chatdialog.meta.startedAt"
              description="Line below the title with the start date of the gesprek"
              defaultMessage="Gesprek gestart op {date}"
              values={{
                date: (
                  <time dateTime={data.startedAt}>
                    {formatDate(data.startedAt)}
                  </time>
                ),
              }}
            />
            {' – '}
            {getStatusText(intl, data.status, data.awaiting)}
          </>
        }
        caseNumber={intl.formatMessage(
          {
            id: 'chatdialog.caseNumber',
            description: 'Case number of the zaak the gesprek is about',
            defaultMessage: 'Zaaknummer: {identification}',
          },
          { identification: data.zaak.identification }
        )}
        form={
          showForm ? (
            <ChatMessageForm
              method="post"
              encType="multipart/form-data"
              textareaName="text"
              fileInputName="file"
              accept={accept}
              error={formError?.trim() || undefined}
              textareaProps={{ defaultValue: formValue }}
              {...htmxAttributes}
            />
          ) : undefined
        }
      >
        {data.bijdragen.map((bijdrage) => (
          <ChatDialogItem key={bijdrage.uuid}>
            <ChatMessage message={bijdrageToMessage(intl, bijdrage)} />
          </ChatDialogItem>
        ))}
      </MijnServicesChatDialog>
    </div>
  );
};

export default ChatDialog;
