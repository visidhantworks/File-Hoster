document.addEventListener("DOMContentLoaded", () => {
  const fileInput = document.getElementById("fileInput");
  const fileLabelText = document.getElementById("fileLabelText");

  if (fileInput && fileLabelText) {
    fileInput.addEventListener("change", () => {
      if (fileInput.files.length > 0) {
        fileLabelText.textContent = fileInput.files[0].name;
      } else {
        fileLabelText.textContent = "Click to choose a file";
      }
    });
  }
});
