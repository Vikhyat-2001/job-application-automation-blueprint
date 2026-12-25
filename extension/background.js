// Clicking the toolbar button fills the current page. Nothing runs on its own.
chrome.action.onClicked.addListener((tab) => {
  chrome.tabs.sendMessage(tab.id, { type: "fill" }).catch(() => {
    // Not a supported job site, or the page was open before the extension was loaded.
    chrome.action.setBadgeText({ tabId: tab.id, text: "?" });
  });
});
