// Lets the agent read company and title pairs, so it never shows you a role twice.
//
// In your Apps Script project:
// 1. Delete your existing doPost and doGet, then paste in everything below.
//    Keep your SHEET_NAME, SPREADSHEET_ID, appendRow and today exactly as they are.
// 2. Project Settings, Script Properties: add TRACKER_READ_TOKEN with a long random value.
// 3. Deploy, Manage deployments, edit the existing one, Version: New version, Deploy.
//    Editing the existing deployment keeps the same URL, so your tracker app keeps working.

function doPost(e) {
  try {
    const data = JSON.parse(e.postData.contents);
    if (data.action === "list_tracker") return json(listTracker(data.token));
    if (data.action) throw new Error("Unknown action");
    return json({ success: true, row: appendRow(data) });
  } catch (err) {
    return json({ success: false, error: err.message });
  }
}

function doGet() {
  // Health check. The agent reads the version before it sends anything.
  return json({ status: "ok", sheet: SHEET_NAME, version: 2 });
}

function listTracker(token) {
  const expected = PropertiesService.getScriptProperties().getProperty("TRACKER_READ_TOKEN");
  if (!expected || token !== expected) throw new Error("Not authorised");
  const sheet = SpreadsheetApp.openById(SPREADSHEET_ID).getSheetByName(SHEET_NAME);
  const count = Math.max(sheet.getLastRow() - 1, 1);
  const rows = sheet.getRange(2, 3, count, 2).getValues()
    .filter((r) => r[0] && r[1])
    .map((r) => [String(r[0]), String(r[1])]);
  return { success: true, rows: rows };
}

function json(body) {
  return ContentService
    .createTextOutput(JSON.stringify(body))
    .setMimeType(ContentService.MimeType.JSON);
}
