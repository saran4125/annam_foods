"""Downloadable documents from frozen financial snapshots, without remote fetches."""
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from django.conf import settings
from django.utils import timezone
from .presentation import receipt_details


def _document(title, paragraphs, rows, *, emphasized=(), item_rows=0):
    font = 'AnnamReceipt'
    if font not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(font, str(Path(settings.BASE_DIR) / 'resources/fonts/DejaVuSans.ttf')))
    if 'AnnamReceiptBold' not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont('AnnamReceiptBold', str(Path(settings.BASE_DIR) / 'resources/fonts/DejaVuSans-Bold.ttf')))
    stream = BytesIO()
    style = ParagraphStyle('receipt', fontName=font, fontSize=10, leading=15, wordWrap='CJK')
    bold = ParagraphStyle('prominent', parent=style, fontName='AnnamReceiptBold', fontSize=13, leading=18)
    def para(value, prominent=False):
        return Paragraph(escape(str(value)).replace('\n', '<br/>'), bold if prominent else style)
    story = [para(title), Spacer(1, 12)]
    for value in paragraphs:
        if value:
            story.extend([para(value, value in emphasized), Spacer(1, 6)])
    table = Table([[para(a, 0 < index <= item_rows), para(b)] for index,(a,b) in enumerate(rows)], colWidths=[350, 145], repeatRows=1, hAlign='LEFT')
    table.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('LINEBELOW',(0,0),(-1,0),1,colors.grey),('BOTTOMPADDING',(0,0),(-1,-1),8)]))
    story.append(table)
    SimpleDocTemplate(stream, title=title, author='Annam Foods', leftMargin=40, rightMargin=40).build(story)
    return stream.getvalue()


def _invoice_logo(source):
    """Only local, public image files; PDF rendering never makes network requests."""
    from urllib.parse import unquote, urlsplit
    from django.contrib.staticfiles import finders
    parsed=urlsplit(source or '')
    relative=unquote(parsed.path.removeprefix('/media/')) if parsed.path.startswith('/media/') else ''
    if relative and '..' not in Path(relative).parts and not relative.startswith('website/'):
        root=Path(settings.MEDIA_ROOT).resolve()
        candidate=(root/relative).resolve()
        if candidate.is_relative_to(root) and candidate.is_file():return candidate
        bundled=finders.find('public-media/'+relative)
        if bundled:return Path(bundled)
    return None


def invoice_pdf(invoice):
    """A4 invoice with the same columns/sections as the browser print layout."""
    from decimal import Decimal
    from reportlab.lib.enums import TA_CENTER, TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.platypus import Image, KeepTogether, LongTable
    for name,file in [('AnnamReceipt','DejaVuSans.ttf'),('AnnamReceiptBold','DejaVuSans-Bold.ttf')]:
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name,str(Path(settings.BASE_DIR)/'resources/fonts'/file)))
    bill=receipt_details(invoice);seller,buyer=invoice.seller,invoice.buyer
    normal=ParagraphStyle('invoice',fontName='AnnamReceipt',fontSize=9,leading=12,wordWrap='CJK')
    def para(text, *, bold=False, size=9, align=0):
        style=ParagraphStyle('cell',parent=normal,fontName='AnnamReceiptBold' if bold else 'AnnamReceipt',fontSize=size,leading=size*1.5,spaceAfter=2,alignment=align)
        return Paragraph(escape(str(text or '')).replace('\n','<br/>'),style)
    def money(value):return f'₹{Decimal(str(value)):.2f}'
    width=A4[0]-20*mm
    def table(rows, widths, *, grid=False, repeat=0):
        t=LongTable(rows,colWidths=widths,repeatRows=repeat,hAlign='LEFT')
        styles=[('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]
        if grid:styles += [('GRID',(0,0),(-1,-1),.5,colors.HexColor('#888888')),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#f1f1f1'))]
        t.setStyle(TableStyle(styles));return t
    seller_block=[];logo=_invoice_logo(bill['logo_url'])
    if logo:
        from PIL import Image as PILImage
        with PILImage.open(logo) as image:w,h=image.size
        scale=min(82/w,42/h);seller_block += [Image(str(logo),width=w*scale,height=h*scale,hAlign='LEFT'),Spacer(1,5)]
    seller_block += [para(seller.get('name'),bold=True,size=12),para(seller.get('address')),para(' · '.join(filter(None,[seller.get('state'),('State code '+seller['state_code']) if seller.get('state_code') else ''])))]
    if seller.get('gstin'):seller_block.append(para('GSTIN: '+seller['gstin']))
    if bill['tagline']:seller_block.append(para(bill['tagline'],size=8))
    meta=[para(('Order reference: ' if bill['is_summary'] else 'Invoice No: ')+invoice.number,bold=True,size=8,align=TA_RIGHT),para(('Order date: ' if bill['is_summary'] else 'Invoice date: ')+timezone.localtime(invoice.issued_at).strftime('%d-%m-%Y'),size=8,align=TA_RIGHT)]
    if bill['is_summary']:meta=[para('Order reference:',bold=True,size=8,align=TA_RIGHT),para(invoice.number,bold=True,size=8,align=TA_RIGHT),para('Order date: '+timezone.localtime(invoice.issued_at).strftime('%d-%m-%Y'),size=8,align=TA_RIGHT)]
    if bill['is_credit'] and invoice.original_id:meta.append(para('Original bill: '+invoice.original.number,size=8,align=TA_RIGHT))
    heading=[para(word,bold=True,size=12,align=TA_CENTER) for word in ('ORDER','SUMMARY')] if bill['is_summary'] else [para(bill['document_title'],bold=True,size=12,align=TA_CENTER)]
    if bill['header_cod']:
        badge_text=Paragraph('Cash on delivery',ParagraphStyle('cod-badge',parent=normal,fontName='AnnamReceiptBold',fontSize=11,leading=15,alignment=TA_CENTER,textColor=colors.HexColor('#146936')))
        badge=Table([[badge_text]],colWidths=[width*.24-12],cornerRadii=[8,8,8,8])
        badge.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),colors.HexColor('#e5f2e9')),('TEXTCOLOR',(0,0),(-1,-1),colors.HexColor('#146936')),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]))
        heading += [Spacer(1,6),badge]
    header=table([[seller_block,heading,meta]],[width*.40,width*.24,width*.36]);header.setStyle(TableStyle([('LINEBELOW',(0,0),(-1,-1),.6,colors.grey)]))
    shipping=[para('Collection details' if bill['collection'] else 'Shipping address',bold=True),para(buyer.get('name'),bold=True,size=12),para(buyer.get('phone'))]
    if bill['collection']:shipping.append(para('Collection'))
    if bill['address_lines']:shipping.extend(para(line,bold=True,size=10) for line in bill['address_lines'])
    if bill['delivery_date']:shipping.append(para(('Collection' if bill['collection'] else 'Delivery')+': '+bill['delivery_date'].strftime('%d-%m-%Y'),size=8))
    billing=[para('Billing address',bold=True)]
    if buyer.get('business_name') or buyer.get('name'):billing.append(para(buyer.get('business_name') or buyer['name'],bold=True,size=12))
    if buyer.get('phone'):billing.append(para(buyer['phone']))
    if bill['billing_address_lines']:billing.extend(para(line,bold=True,size=10) for line in bill['billing_address_lines'])
    else:billing.append(para('Collection / takeaway' if bill['collection'] else 'Not provided',size=10))
    if buyer.get('gstin'):billing.append(para('GSTIN: '+buyer['gstin']))
    order_meta=[para('Order No: '+str(buyer.get('order_no','')),bold=True,size=8,align=TA_RIGHT)]
    if buyer.get('slot'):order_meta.append(para('Meal: '+buyer['slot'],size=8,align=TA_RIGHT))
    addresses=table([[shipping,billing,order_meta]],[width*.40,width*.33,width*.27]);addresses.setStyle(TableStyle([('LINEBELOW',(0,0),(-1,-1),.5,colors.grey)]))
    story=[header,Spacer(1,6),addresses,Spacer(1,10)]
    rows=[[para('Credited items' if bill['is_credit'] else 'Item',bold=True),para('Quantity',bold=True,size=8,align=TA_CENTER),para('Unit price',bold=True,align=TA_RIGHT),para('Total',bold=True,align=TA_RIGHT)]]
    for line in bill['product_lines']:
        description=[para(line['description'],bold=True,size=11)]
        if bill['is_credit']:description.append(para('Original order: '+str(buyer.get('order_no','')),size=8))
        if line.get('sac'):description.append(para('SAC / HSN: '+str(line['sac']),size=8))
        if line['discount_amount']:description.append(para('Discount: '+money(line['discount_amount']),size=8))
        if bill['tax_registered']:description.append(para(f"Taxable: {money(line['taxable'])} · GST {line['tax_rate']}%: {money(line['tax'])}",size=8))
        rows.append([description,para(line['quantity'],bold=True,size=12,align=TA_CENTER),para(money(line['unit_price']),size=10,align=TA_RIGHT),para(money(line['amount']),size=10,align=TA_RIGHT)])
    story.append(table(rows,[width*.50,width*.12,width*.19,width*.19],grid=True,repeat=1))
    totals=[['Subtotal'+(' (taxable)' if bill['tax_registered'] else ''),bill['items_subtotal']]]
    if bill['delivery_line']:totals.append(['Delivery charge'+(' (taxable)' if bill['tax_registered'] else ''),bill['delivery_amount']])
    if bill['discount'] and not bill['is_credit']:totals.append(['Discount included above',bill['discount']])
    if bill['tax_registered']:totals += [[label,getattr(invoice,label.lower())] for label in ('CGST','SGST','IGST')]
    if bill['summary_adjustment']:totals.append(['Tax, discounts & rounding',bill['summary_adjustment']])
    if invoice.round_off:totals.append(['Round off',invoice.round_off])
    total_label='Order total' if bill['is_summary'] else 'Credit total' if bill['is_credit'] else 'Original total' if bill['payment_refunded'] else 'Total paid' if bill['payment_received'] else 'Total payable'
    total_rows=[[para(label,size=9),para(money(amount),bold=True,size=9,align=TA_RIGHT)] for label,amount in totals]
    total_rows.append([para(total_label,bold=True,size=11),para(money(invoice.total),bold=True,size=13,align=TA_RIGHT)])
    total_table=table(total_rows,[width*.48*.56-6,width*.48*.44-6]);total_table.setStyle(TableStyle([('LINEABOVE',(0,len(total_rows)-1),(-1,-1),.5,colors.grey),('RIGHTPADDING',(-1,0),(-1,-1),0)]))
    bottom=[Spacer(1,6),table([[para('In words: '+invoice.amount_words,size=8),total_table]],[width*.52,width*.48])]
    status=bill['summary_payment_label'] if bill['is_summary'] else 'Credit note issued' if bill['is_credit'] else 'Payment refunded' if bill['payment_refunded'] else 'Payment received' if bill['payment_received'] else 'Cash on delivery' if bill['cash_on_delivery'] else 'UNPAID — payment not received'
    payment=[]
    if not bill['header_cod']:
        if not bill['is_credit']:payment.append(para('Mode of payment: '+bill['payment_label'],bold=True,size=11))
        payment.append(para(status,bold=True,size=10))
    if bill['issued_unpaid'] and not bill['payment_received'] and not bill['payment_refunded']:payment.append(para('Amount due: '+money(bill['amount_due']),bold=True,size=10))
    if bill['settlement_reference']:payment.append(para(('Reason' if bill['is_credit'] else 'Reference')+': '+bill['settlement_reference'],size=8))
    band=table([[payment]],[width]);band.setStyle(TableStyle([('LINEABOVE',(0,0),(-1,-1),.5,colors.grey),('LINEBELOW',(0,0),(-1,-1),.5,colors.grey)]));bottom.append(band)
    if buyer.get('courier_deferred'):bottom.append(para('Courier charges are payable separately after dispatch.',size=8))
    if seller.get('gst_mode')=='composition':bottom.append(para('Composition taxable person, not eligible to collect tax on supplies.',size=8))
    for label,value in bill['bank_rows']:bottom.append(para(label+': '+value,size=8))
    if seller.get('fssai_no'):bottom.append(para('FSSAI: '+seller['fssai_no'],size=8))
    if bill['is_summary']:bottom.append(para('Order summary — not a tax invoice. This summary does not confirm payment. The numbered invoice will be available once issued by the kitchen.',size=8))
    if seller.get('footer'):bottom.append(para(seller['footer'],size=8))
    story.append(KeepTogether(bottom))
    def footer(canvas,doc):
        canvas.saveState();canvas.setFont('AnnamReceipt',7);canvas.drawRightString(A4[0]-10*mm,8*mm,f'{invoice.number} · Page {doc.page}');canvas.restoreState()
    stream=BytesIO();SimpleDocTemplate(stream,pagesize=A4,title=bill['document_title']+' '+invoice.number,author=seller.get('name','Annam Foods'),leftMargin=10*mm,rightMargin=10*mm,topMargin=10*mm,bottomMargin=22*mm).build(story,onFirstPage=footer,onLaterPages=footer)
    return stream.getvalue()


def test_receipt_pdf(order):
    rows = [('Simulated items', 'Amount')]
    rows.extend((f"{line['name']} · {line['quantity']} × ₹{line['unit_price']}", f"₹{line['line_total']}") for line in order.items)
    rows.extend([('Delivery', f'₹{order.delivery_fee}'), ('Simulated total', f'₹{order.total}')])
    return _document('TEST / SIMULATED PAYMENT / NOT AN INVOICE',
                     [order.order_no, order.buyer_name, 'No real money collected. No financial invoice number allocated.'], rows)


def order_summary_pdf(order):
    from .presentation import order_summary_document
    return invoice_pdf(order_summary_document(order))
