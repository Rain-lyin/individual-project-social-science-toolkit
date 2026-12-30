---
name: academic-keyword-extractor
description: This skill should be used when users ask to "extract academic keywords", "generate paper keywords", "normalize keywords for literature screening", or turn a title and abstract into a keyword list. It extracts and ranks candidate keywords with evidence phrases from supplied text; it does not retrieve literature, invent metadata, or verify citations.
---

# Academic Keyword Extractor

> 示例说明：本文件是 `skill-example.md`，仅用于展示 Skill 文档结构；如需安装，应将内容放入新目录的 `SKILL.md` 并按需验证。本示例不会在当前项目中被注册。

## Inputs

- A paper title, abstract, or author keyword list supplied by the user.
- Optional: target language, maximum number of keywords (default 8), and output format (`markdown` or `json`).

## Outputs

- A ranked keyword list; each keyword includes a short evidence phrase from the supplied text.
- When JSON is requested, return `{"keywords": [{"term": "...", "rank": 1, "evidence": "..."}]}`.
- Do not add facts that are absent from the supplied text.

## Workflow

1. Check that the supplied text contains enough content; ask for a title or abstract when both are missing or the text is too short.
2. Identify concepts, methods, data, population, and setting expressed in the supplied text.
3. Normalize capitalization and duplicates while preserving the author's terminology.
4. Rank candidate keywords by centrality to the supplied text and respect the requested maximum.
5. Return only terms supported by the text, with evidence phrases; when fewer than the requested number are supported, return fewer and state the limitation.

## Boundaries

- Do not search the web, call literature APIs, invent references, or claim that a keyword is an official database term.
- If a request asks for unavailable metadata (for example an author list not present in the input), state that it cannot be extracted.

## Example

For the synthetic abstract in this example case, a maximum of 5 Chinese keywords could be: 居民收入增长；家庭消费结构升级；教育文化娱乐支出占比；合成家庭调查；因果识别限制。Each term must be traceable to the supplied abstract; see `keyword-result.md` for evidence phrases.
