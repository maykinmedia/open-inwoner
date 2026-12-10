import { render, screen } from '@testing-library/preact';
import { describe, it, expect, beforeAll, vi } from 'vitest';
import { ChatDialog, CHATDIALOG_DEFINITION } from '.';
import type { IGesprekWeergave } from '.';
import {
  bijdrageToMessage,
  formatDate,
  formatFileSize,
  formatTime,
  getFileType,
  textToParagraphs,
} from './ChatDialog';
import { MOCK_BIJDRAGEN, MOCK_GESPREK, MOCK_GESPREK_EMPTY } from './mocks';
import { WebComponentLoader } from '@react/lib/web-component';

// Helper: Mount gesprek data in script tag
function mountGesprekData(id: string, data: IGesprekWeergave): () => void {
  const script = document.createElement('script');
  script.type = 'application/json';
  script.id = id;
  script.textContent = JSON.stringify(data);
  document.body.appendChild(script);
  return () => document.body.removeChild(script);
}

describe('ChatDialog', () => {
  describe('helpers', () => {
    it('formats a date as dd-mm-yyyy in Dutch time', () => {
      expect(formatDate('2026-08-31T09:10:00+02:00')).toBe('31-08-2026');
    });

    it('formats a time as hh:mm in Dutch time', () => {
      expect(formatTime('2026-08-31T09:10:00+02:00')).toBe('09:10');
      expect(formatTime('2026-08-31T07:10:00Z')).toBe('09:10');
    });

    it('formats file sizes', () => {
      expect(formatFileSize(null)).toBeUndefined();
      expect(formatFileSize(512)).toBe('512 B');
      expect(formatFileSize(233472)).toBe('228 kB');
      expect(formatFileSize(1048576)).toBe('1 MB');
      expect(formatFileSize(1572864)).toBe('1,5 MB');
    });

    it('gets the file type from the file name', () => {
      expect(getFileType('wasmachine.png')).toBe('png');
      expect(getFileType('Offerte.PDF')).toBe('pdf');
      expect(getFileType('zonder-extensie')).toBeUndefined();
      expect(getFileType(null)).toBeUndefined();
    });

    it('splits text into paragraphs and drops empty lines', () => {
      expect(textToParagraphs('Eerste regel.\n\nTweede regel.\n')).toEqual([
        'Eerste regel.',
        'Tweede regel.',
      ]);
    });

    it('maps an own bijdrage to a resident message', () => {
      const message = bijdrageToMessage(MOCK_BIJDRAGEN[1]);
      expect(message.variant).toBe('resident');
      expect(message.author).toBe('Jij');
      expect(message.dateTime).toBe('2026-08-31T09:10:00+02:00');
      expect(message.time).toBe('31-08-2026 - 09:10');
      expect(message.attachments?.[0]).toMatchObject({
        fileName: 'Foto wasmachine',
        fileType: 'png',
        fileSize: '228 kB',
        href: MOCK_BIJDRAGEN[1].bijlagen[0].downloadUrl,
      });
    });

    it('maps a bijdrage from the gemeente to an organization message', () => {
      const message = bijdrageToMessage(MOCK_BIJDRAGEN[2]);
      expect(message.variant).toBe('organization');
      expect(message.author).toBe('Gemeente Voorbeeld');
      expect(message.attachments?.[0].fileType).toBeUndefined();
      expect(message.attachments?.[0].fileSize).toBeUndefined();
    });
  });

  describe('component', () => {
    it('renders without crashing with valid data via script tag', () => {
      const jsonScriptId = 'test-chat-dialog-1';
      const cleanup = mountGesprekData(jsonScriptId, MOCK_GESPREK);

      render(<ChatDialog jsonScriptId={jsonScriptId} />);
      expect(screen.getByText('Vraag over mijn aanvraag')).toBeInTheDocument();

      cleanup();
    });

    it('renders the title as h2 by default', () => {
      render(<ChatDialog gesprek={MOCK_GESPREK} />);
      expect(
        screen.getByRole('heading', {
          level: 2,
          name: 'Vraag over mijn aanvraag',
        })
      ).toBeInTheDocument();
    });

    it('renders the title with a custom heading level', () => {
      render(<ChatDialog gesprek={MOCK_GESPREK} headingLevel={3} />);
      expect(
        screen.getByRole('heading', {
          level: 3,
          name: 'Vraag over mijn aanvraag',
        })
      ).toBeInTheDocument();
    });

    it('renders the start date and case number', () => {
      const { container } = render(<ChatDialog gesprek={MOCK_GESPREK} />);
      expect(screen.getByText(/Gesprek gestart op/)).toBeInTheDocument();
      expect(
        container.querySelector('time[datetime="2026-08-31T09:10:00+02:00"]')
      ).not.toBeNull();
      expect(
        screen.getByText('Zaaknummer: ZAAK-2026-0000004503')
      ).toBeInTheDocument();
    });

    it('renders all bijdragen', () => {
      render(<ChatDialog gesprek={MOCK_GESPREK} />);
      expect(
        screen.getByText(
          'Uw gesprek is gestart. U krijgt binnen 5 werkdagen een reactie.'
        )
      ).toBeInTheDocument();
      expect(screen.getByText('Mijn wasmachine is kapot.')).toBeInTheDocument();
      expect(screen.getByText('Bedankt voor uw bericht.')).toBeInTheDocument();
      expect(screen.getByText('Hierbij de offerte.')).toBeInTheDocument();
    });

    it('shows "Jij" for own bijdragen and the name for others', () => {
      render(<ChatDialog gesprek={MOCK_GESPREK} />);
      expect(screen.getAllByText(/Jij/).length).toBeGreaterThan(0);
      expect(screen.getAllByText(/Gemeente Voorbeeld/).length).toBeGreaterThan(
        0
      );
    });

    it('renders attachments as download links', () => {
      const { container } = render(<ChatDialog gesprek={MOCK_GESPREK} />);
      MOCK_GESPREK.bijdragen
        .flatMap((bijdrage) => bijdrage.bijlagen)
        .forEach((bijlage) => {
          expect(
            container.querySelector(`a[href="${bijlage.downloadUrl}"]`)
          ).not.toBeNull();
        });
    });

    it('renders the title without bijdragen', () => {
      render(<ChatDialog gesprek={MOCK_GESPREK_EMPTY} />);
      expect(screen.getByText('Vraag over mijn aanvraag')).toBeInTheDocument();
      expect(screen.queryByText('Mijn wasmachine is kapot.')).toBeNull();
    });

    it('renders nothing when the script tag does not exist', () => {
      const { container } = render(
        <ChatDialog jsonScriptId="does-not-exist" />
      );
      expect(container.firstChild).toBeNull();
    });

    it('renders nothing when no props provided', () => {
      const { container } = render(<ChatDialog />);
      expect(container.firstChild).toBeNull();
    });
  });

  describe('Web Component', () => {
    beforeAll(async () => {
      await WebComponentLoader.importWebComponent(
        CHATDIALOG_DEFINITION.tagName
      );
    });

    describe('definition', () => {
      it('registers the oip-chat-dialog custom element', () => {
        expect(customElements.get('oip-chat-dialog')).toBeDefined();
      });

      it('uses the correct tag name', () => {
        expect(CHATDIALOG_DEFINITION.tagName).toBe('oip-chat-dialog');
      });

      it('has gesprek, jsonScriptId and headingLevel props', () => {
        expect(CHATDIALOG_DEFINITION.propNames).toEqual([
          'gesprek',
          'jsonScriptId',
          'headingLevel',
        ]);
      });

      it('does not use shadow DOM', () => {
        expect(CHATDIALOG_DEFINITION.options?.shadow).toBe(false);
      });
    });

    describe('rendering', () => {
      it('renders the gesprek from a script tag', async () => {
        const jsonScriptId = 'test-chat-dialog-wc';
        const cleanup = mountGesprekData(jsonScriptId, MOCK_GESPREK);

        const element = document.createElement('oip-chat-dialog');
        document.body.appendChild(element);
        (element as HTMLElement & { jsonScriptId?: string }).jsonScriptId =
          jsonScriptId;

        await vi.waitFor(() => {
          expect(element.textContent).toContain('Vraag over mijn aanvraag');
        });

        element.remove();
        cleanup();
      });
    });
  });
});
