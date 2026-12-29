import { statsDateKey } from "./stats/dashboard.js";

export function bindBackupSettings(root, { api, prepare, speech, onRestored }) {
  const download = root.querySelector("[data-backup-download]");
  const restore = root.querySelector("[data-backup-restore]");
  const input = root.querySelector("[data-backup-file]");
  const status = root.querySelector("[data-backup-status]");
  const dialog = root.ownerDocument.getElementById("restoreBackupDialog");
  const cancel = dialog.querySelector("[data-restore-cancel]");
  const confirm = dialog.querySelector("[data-restore-confirm]");
  const message = dialog.querySelector("[data-restore-status]");
  const reminder = message.textContent;
  let restored = false;

  function showStatus(text) {
    status.hidden = false;
    status.textContent = text;
    status.scrollIntoView({ block: "nearest" });
  }

  download.addEventListener("click", async () => {
    download.disabled = restore.disabled = true;
    showStatus("Preparing backup…");
    try {
      await prepare();
      const zip = await api.downloadBackup();
      const link = document.createElement("a");
      link.href = URL.createObjectURL(zip);
      link.download = `sprechly-${statsDateKey()}.zip`;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(link.href), 60000);
      showStatus("Download started. Keep your ZIP somewhere private.");
    } catch (error) {
      showStatus(error.message);
    } finally {
      download.disabled = restore.disabled = false;
    }
  });

  restore.addEventListener("click", () => input.click());
  input.addEventListener("change", () => {
    if (!input.files.length) return;
    status.hidden = true;
    dialog.querySelector("[data-backup-name]").textContent = input.files[0].name;
    dialog.showModal();
  });
  dialog.addEventListener("cancel", event => {
    if (confirm.disabled) event.preventDefault();
  });
  dialog.addEventListener("close", () => {
    input.value = "";
    if (restored) window.location.reload();
  });
  cancel.addEventListener("click", () => dialog.close());
  confirm.addEventListener("click", async () => {
    if (restored) return dialog.close();
    confirm.disabled = cancel.disabled = true;
    message.textContent = "Checking and restoring your backup…";
    const keepProgress = speech.keepSavedPlaybackProgress;
    let resumeSaves;
    try {
      resumeSaves = await prepare({ restoring: true });
      // Reload may run before the reply arrives, even after the server replaced the data.
      speech.keepSavedPlaybackProgress = true;
      const result = await api.restoreBackup(input.files[0]);
      if (!result.ok) throw new Error("Restore couldn’t be confirmed. Reload to check your data.");
      restored = true;
      onRestored?.();
      dialog.querySelector("h2").textContent = "Backup restored";
      dialog.querySelector("#restoreBackupText").hidden = true;
      message.textContent = result.recovery_path
        ? `Your previous data is saved in ${result.recovery_path}`
        : "Reload Sprechly to see your data.";
      if (result.manual_recovery_path) {
        message.textContent += ` Some files need manual recovery. Extract them from ${result.manual_recovery_path}`;
      }
      cancel.hidden = true;
      confirm.classList.remove("danger");
      confirm.textContent = "Reload Sprechly";
    } catch (error) {
      // Only a 500 or a lost reply can mean that saved data changed.
      if (error.status && error.status !== 500) {
        speech.keepSavedPlaybackProgress = keepProgress;
        resumeSaves?.();
      }
      dialog.close();
      message.textContent = reminder;
      showStatus(error.network ? "Restore couldn’t be confirmed. Reload to check your data." : error.message);
    } finally {
      confirm.disabled = cancel.disabled = false;
      if (restored) confirm.focus();
    }
  });
}
