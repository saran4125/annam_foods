/* Download the authenticated server PDF. The native invoice renderer now shares
   the A4 layout with the invoice screen and print view; no canvas copy is needed. */
(()=>{
  document.addEventListener('click',event=>{
    const link=event.target.closest('a[data-pdf-source],a[data-invoice-download]');
    if(!link||link.hidden||!link.getAttribute('href'))return;
    const url=new URL(link.href,location.href);
    if(url.origin!==location.origin)return;
    if(link.dataset.pdfFilename)link.download=link.dataset.pdfFilename;
  });
})();
