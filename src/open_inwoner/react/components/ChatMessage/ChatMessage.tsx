import {
  ChatMessage as MijnServicesChatMessage,
  ChatMessageText,
  type ChatMessageAttachmentProps,
  type ChatMessageVariant,
} from '@mijnservices/chat-message';
import { usePropsOrScriptData } from '@react/lib/json';
import { AnyComponent as AC } from 'preact';
import '@mijnservices/chat-message/index.css';
import './ChatMessage.scss';

/** One message, as it comes from Django (json_script) or mock data */
export interface IChatMessageData {
  variant: ChatMessageVariant;
  author: string;
  authorPrefix?: string;
  dateTime: string;
  time: string;
  timePrefix?: string;
  status?: string;
  paragraphs: string[];
  attachments?: ChatMessageAttachmentProps[];
}

export interface IChatMessageProps {
  /** Message as object (Storybook/tests or parent component) */
  message?: IChatMessageData;
  /** Id of a <script type="application/json"> made by json_script */
  jsonScriptId?: string;
}

const ChatMessage: AC<IChatMessageProps> = ({ message, jsonScriptId }) => {
  const data = usePropsOrScriptData<IChatMessageData>(message, jsonScriptId);

  if (!data) return <></>;

  const { paragraphs = [], ...messageProps } = data;

  return (
    <MijnServicesChatMessage {...messageProps}>
      {paragraphs.map((text, index) => (
        <ChatMessageText key={index}>{text}</ChatMessageText>
      ))}
    </MijnServicesChatMessage>
  );
};

export default ChatMessage;
