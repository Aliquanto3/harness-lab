// S28: the two helpers of the RAG workshop's files, in a module with no effect: a page may import
// them without starting the workshop (`rag.js` starts it when it is loaded).

export const $ = (id) => document.getElementById(id);

export function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}
