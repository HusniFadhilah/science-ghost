/** Text extraction in the browser. The file never leaves the device. */
export async function readFile(file: File): Promise<string> {
  if (file.size > 20 * 1024 * 1024) throw new Error("too_large");
  const name = file.name.toLowerCase();
  if (name.endsWith(".docx")) {
    const mammoth = (await import("mammoth")).default;
    return (await mammoth.extractRawText({ arrayBuffer: await file.arrayBuffer() })).value;
  }
  if (name.endsWith(".pdf")) {
    const pdfjs = await import("pdfjs-dist");
    pdfjs.GlobalWorkerOptions.workerSrc = new URL("pdfjs-dist/build/pdf.worker.min.mjs", import.meta.url).toString();
    const doc = await pdfjs.getDocument({ data: new Uint8Array(await file.arrayBuffer()) }).promise;
    const pages: string[] = [];
    for (let i = 1; i <= doc.numPages; i++) {
      const content = await (await doc.getPage(i)).getTextContent();
      pages.push(content.items.map((it) => ("str" in it ? it.str + (it.hasEOL ? "\n" : "") : "")).join(""));
    }
    await doc.loadingTask.destroy();
    const text = pages.join("\n");
    if (text.trim().length < 20) throw new Error("no_text");
    return text;
  }
  return file.text();
}
