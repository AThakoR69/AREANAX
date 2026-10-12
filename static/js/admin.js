// ==========================================================================
// ArenaX — Admin Dashboard & OCR Table Helpers
// ==========================================================================

function addOcrRow() {
  const tableBody = document.getElementById("ocr-rows-container");
  if (!tableBody) return;

  const currentCount = tableBody.querySelectorAll("tr").length + 1;
  const newRow = document.createElement("tr");
  newRow.innerHTML = `
    <td><input type="number" name="rank[]" class="form-control cyber-input text-center" value="${currentCount}" required></td>
    <td><input type="text" name="team_name[]" class="form-control cyber-input" placeholder="Team Name" required></td>
    <td><input type="number" name="kills[]" class="form-control cyber-input text-center" value="0" required></td>
    <td class="text-center"><button type="button" class="btn btn-sm btn-danger" onclick="this.closest('tr').remove()"><i class="bi bi-trash"></i></button></td>
  `;
  tableBody.appendChild(newRow);
}
