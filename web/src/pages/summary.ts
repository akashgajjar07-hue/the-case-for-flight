import { initShell, ready } from "../site/shell.ts";
import "./summary.css";

initShell();
document.getElementById("print")?.addEventListener("click", () => print());
ready();
