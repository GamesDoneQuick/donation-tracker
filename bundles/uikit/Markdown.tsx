import React from 'react';
import cn from 'classnames';
import ReactMarkdown from 'react-markdown';

import Anchor from './Anchor';

import styles from './Markdown.mod.css';

type MarkdownProps = {
  className?: cn.Argument;
  inline?: boolean;
  children: string;
};

// By default, we don't want to allow arbitrary markdown elements as they
// can have uncontrolled consequences. For example, embedding lots of large
// images, arbitrary HTML, and generally unwanted styles.
//
// The types defined here effectively allow users to write paragraphs of text
// with emphasized inline elements.
const DEFAULT_ALLOWED_ELEMENTS = ['p', 'br', 'em', 'strong', 'ul', 'ol', 'li', 'a', 'code'];

function MarkdownAnchor({
  node: _node,
  href,
  className,
  children = null,
}: React.AnchorHTMLAttributes<HTMLAnchorElement> & { node?: unknown }) {
  if (href && href.startsWith('/') && !href.startsWith('//')) {
    return (
      <a href={href} className={cn('block-external', className)}>
        {children}
      </a>
    );
  }
  return (
    <Anchor href={href} className={className}>
      {children}
    </Anchor>
  );
}

function MarkdownInlineParagraph({ children }: { children?: React.ReactNode; node?: unknown }) {
  return <span className={styles.inlineBlock}>{children}</span>;
}

const DEFAULT_RENDERERS = {
  a: MarkdownAnchor,
};

const INLINE_RENDERERS = {
  a: MarkdownAnchor,
  p: MarkdownInlineParagraph,
};

/**
 `Markdown` renders markdown content into a `React.ReactNode` to easily display
 rich, user-defined content. It is intended to be used _inside_ of a text
 container (e.g., `Text`, or `Header`) to inherit appropriate styling based on
 the current theme.

 This component does not explicitly define any styling for the elements it
 renders, so that consumers can freely modify it as necessary.
*/
const Markdown = (props: MarkdownProps) => {
  const { className, inline = false, children } = props;

  return (
    <ReactMarkdown
      className={cn(styles.markdown, className)}
      allowedElements={DEFAULT_ALLOWED_ELEMENTS}
      components={inline ? INLINE_RENDERERS : DEFAULT_RENDERERS}
      unwrapDisallowed>
      {children}
    </ReactMarkdown>
  );
};

export default React.memo(Markdown);
