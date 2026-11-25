export function replaceEmailPlaceholders(text: string): string {
  let index = 0;
  return text.replace(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi, () => {
    index += 1;
    return `EMAIL_${String(index).padStart(3, "0")}`;
  });
}
