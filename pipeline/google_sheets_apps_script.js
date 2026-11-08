/**
 * Autonomous YouTube Shorts - Google Sheet Auto-Sync Script
 * 
 * HOW TO SET UP IN 60 SECONDS:
 * 1. Open your Google Sheet (or create a new one at sheets.new)
 * 2. Click "Extensions" in the top menu -> "Apps Script"
 * 3. Delete any code in the editor, paste this entire script, and click "Save" (Ctrl+S or Cmd+S)
 * 4. Click the blue "Deploy" button at top right -> "New deployment"
 * 5. Select type: "Web app"
 *    - Description: "Shorts Deal Tracker"
 *    - Execute as: "Me"
 *    - Who has access: "Anyone" (allows pipeline webhook to post rows)
 * 6. Click "Deploy", copy the "Web app URL"
 * 7. Add it to your .env file:
 *    GOOGLE_SHEET_WEBHOOK_URL="https://script.google.com/macros/s/AKfycb.../exec"
 */

function doPost(e) {
  try {
    var sheet = SpreadsheetApp.getActiveSpreadsheet().getActiveSheet();
    var data = JSON.parse(e.postData.contents);
    
    // Auto-create styled headers if brand new sheet
    if (sheet.getLastRow() === 0) {
      var headers = [
        "Date & Time",
        "Product Title",
        "ASIN (1-Click Tag Key)",
        "Deal Price",
        "MRP",
        "Discount",
        "Amazon Affiliate Link",
        "YouTube Video Link",
        "YouTube Studio Edit Link",
        "Tagging Status",
        "Ready Pinned Comment",
        "WhatsApp 1-Click Share"
      ];
      sheet.appendRow(headers);
      
      // Style header row
      var headerRange = sheet.getRange(1, 1, 1, headers.length);
      headerRange.setBackground("#1E293B");
      headerRange.setFontColor("#FFFFFF");
      headerRange.setFontWeight("bold");
      headerRange.setHorizontalAlignment("center");
      sheet.setFrozenRows(1);
    }
    
    // Check for existing ASIN to prevent duplication
    var asinCol = 3; // Column C is ASIN
    var lastRow = sheet.getLastRow();
    var existingRow = -1;
    
    if (lastRow > 1) {
      var asinValues = sheet.getRange(2, asinCol, lastRow - 1, 1).getValues();
      for (var i = 0; i < asinValues.length; i++) {
        if (asinValues[i][0].toString().trim() === data.asin.toString().trim()) {
          existingRow = i + 2;
          break;
        }
      }
    }
    
    var rowData = [
      data.timestamp || new Date().toLocaleString(),
      data.title || "",
      data.asin || "",
      data.deal_price || "",
      data.original_price || "",
      data.discount || "",
      data.affiliate_url || "",
      data.yt_url || "",
      data.studio_edit_url || "",
      data.status || "Ready to Tag",
      data.pinned_comment || "",
      data.whatsapp_share_url || ""
    ];
    
    if (existingRow !== -1) {
      // Update existing row
      sheet.getRange(existingRow, 1, 1, rowData.length).setValues([rowData]);
    } else {
      // Append new unique row
      sheet.appendRow(rowData);
    }
    
    // Auto-fit column widths
    for (var c = 1; c <= 10; c++) {
      sheet.autoResizeColumn(c);
    }
    
    return ContentService.createTextOutput(JSON.stringify({ status: "success", asin: data.asin }))
      .setMimeType(ContentService.MimeType.JSON);
      
  } catch (error) {
    return ContentService.createTextOutput(JSON.stringify({ status: "error", message: error.toString() }))
      .setMimeType(ContentService.MimeType.JSON);
  }
}

function doGet(e) {
  return ContentService.createTextOutput("Autonomous YouTube Shorts Tracker Webhook is Live!");
}

