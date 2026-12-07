/* Small progressive enhancements; all core actions work without JavaScript. */
document.addEventListener('DOMContentLoaded', () => {
  const content = document.getElementById('id_content');
  const wordCount = document.getElementById('editor-word-count');
  if (content && wordCount) {
    const updateCount = () => {
      const words = content.value.trim() ? content.value.trim().split(/\s+/u).length : 0;
      wordCount.textContent = `${words.toLocaleString()} ${words === 1 ? 'word' : 'words'} · ${Math.max(1, Math.ceil(words / 220))} min read`;
    };
    content.addEventListener('input', updateCount);
    updateCount();
  }
  document.querySelectorAll('.has-error input, .has-error textarea, .has-error select').forEach((field) => {
    field.setAttribute('aria-invalid', 'true');
  });
});
