window.__ModuleLoader__.load({
  id: '@local/composer-counter',
  factory(require) {
    const React = require('react')
    const h = React.createElement
    const NS = 'composerCounter'

    const dictionaries = {
      en: {
        countOne: '{count} character',
        countOther: '{count} characters',
        hint: 'Number of characters in the current draft, including spaces and line breaks',
      },
      zh: {
        countOne: '{count} 字符',
        countOther: '{count} 字符',
        hint: '当前草稿的字符数，包含空格和换行',
      },
    }

    const rootStyle = {
      display: 'inline-flex',
      alignItems: 'center',
      gap: '6px',
      minWidth: 0,
      padding: '1px 8px',
      color: 'var(--dsw-alias-label-tertiary)',
      fontSize: 'calc(var(--dsh-content-font-size-secondary, 13px) - 1px)',
      lineHeight: 'calc(20px + var(--dsh-content-font-delta-secondary, 0px))',
      fontVariantNumeric: 'tabular-nums',
      whiteSpace: 'nowrap',
    }

    const iconStyle = {
      display: 'block',
      flex: 'none',
    }

    const graphemes = new Intl.Segmenter(undefined, { granularity: 'grapheme' })

    function ComposerCounter({ useInput, t }) {
      const draft = useInput((state) => state.draft)
      const normalized = draft.replace(/\r\n?/g, '\n')
      const count = Array.from(graphemes.segment(normalized)).length
      const label = t(count === 1 ? 'countOne' : 'countOther', { count })
      return h(
        'span',
        {
          style: rootStyle,
          title: t('hint'),
          'data-composer-counter': '',
        },
        h(
          'svg',
          {
            viewBox: '0 0 16 16',
            width: 14,
            height: 14,
            fill: 'none',
            stroke: 'currentColor',
            strokeWidth: 1.3,
            strokeLinecap: 'round',
            'aria-hidden': true,
            style: iconStyle,
          },
          h('path', { d: 'M2.5 4.5h11M2.5 8h7.5M2.5 11.5h5' }),
        ),
        h('span', null, label),
      )
    }

    return {
      inject: ['slots', 'locale'],
      apply(ctx) {
        ctx.effect(() => {
          const disposers = Object.entries(dictionaries).map(([language, dictionary]) =>
            ctx.locale.register(NS, language, dictionary),
          )
          return () => {
            for (const dispose of disposers) dispose()
          }
        }, 'composer-counter: dictionaries')

        ctx.slots.inject('conversation.composer.dock', () =>
          ctx.slots.register(
            {
              name: 'conversation.composer.dock',
              id: 'composer-counter',
              order: 5,
              locale: NS,
            },
            ComposerCounter,
          ),
        )
      },
    }
  },
})
