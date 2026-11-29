<?php
declare(strict_types=1);
namespace Annam;

/** All amounts and legal details come from the issued immutable snapshot. */
final class InvoicePdf {
    private static function logo(string $source):?string {
        if($source==='/static/branding/annam-bill-logo.png')$source='/media/brand/annam-bill-logo.png';
        $file=Media::file($source)??Media::file('brand/annam-bill-logo.png');
        $file??=ANNAM_ROOT.'/resources/public-files/brand/annam-bill-logo.png';
        if(!is_readable($file))return null;
        $data=file_get_contents($file);
        // Stock PHP hosts may not have GD/Imagick. The bundled print logo has
        // an opaque background, so TCPDF can embed it without those extensions.
        if(!function_exists('imagecreatefrompng')&&!class_exists('Imagick')&&str_starts_with($data,"\x89PNG")&&(in_array(ord($data[25]),[4,6],true)||str_contains($data,'tRNS')))$data=file_get_contents(ANNAM_ROOT.'/resources/public-files/brand/annam-bill-logo-print.jpg');
        return '@'.base64_encode($data);
    }
    private static function document(string $title,string $html,bool $heading=true): string {
        require_once ANNAM_ROOT.'/resources/vendor/tcpdf/tcpdf.php';
        $pdf=new \TCPDF();$pdf->setPrintHeader(false);$pdf->setPrintFooter(false);$pdf->SetCreator('Annam Foods');$pdf->SetTitle($title);$pdf->SetMargins(16,16,16);$pdf->SetAutoPageBreak(true,16);$pdf->SetFont('dejavusans','',10);$pdf->AddPage();$pdf->writeHTML(($heading?'<h1>'.e($title).'</h1>':'').$html);return $pdf->Output('receipt.pdf','S');
    }
    /** The same compact receipt hierarchy as templates/billing/_invoice_body.html. */
    private static function receipt(array $seller,string $title,string $badge,array $meta,string $customer,array $lines,array $totals,string $totalLabel,string $total,string $words,string $notes,bool $credit=false,string $tone='paid'):string {
        require_once ANNAM_ROOT.'/resources/vendor/tcpdf/tcpdf.php';
        $pdf=new \TCPDF();$pdf->setPrintHeader(false);$pdf->setPrintFooter(false);$pdf->SetCreator('Annam Foods');$pdf->SetTitle($title);
        $pdf->SetMargins(26,14,26);$pdf->SetAutoPageBreak(true,16);$pdf->SetFont('dejavusans','',8.5);$pdf->SetTextColor(40,33,27);$pdf->AddPage();
        $muted='#807166';$rule='border-bottom:0.5px solid #dfcdbb;';$dashed='border-bottom:0.5px dashed #cdb79f;';
        $logo=self::logo((string)($seller['logo_url']??''));
        $color=$tone==='paid'?'#176c38':'#885515';$bg=$tone==='paid'?'#e5f3e9':'#fff0d8';
        $html=($logo?'<p align="center"><img src="'.e($logo).'" width="66"></p>':'').'<h2 align="center" style="font-size:17pt;margin:0">'.e($seller['name']).'</h2>';
        if(!empty($seller['tagline']))$html.='<p align="center" style="font-size:7.5pt;color:'.$muted.'">'.e($seller['tagline']).'</p>';
        $html.='<p align="center"><span style="font-size:11pt;color:'.$color.';background-color:'.$bg.'"><b> '.e($badge).' </b></span></p><table cellpadding="3" width="100%" style="'.$dashed.'border-top:0.5px dashed #cdb79f">';
        foreach($meta as $label=>$value)$html.='<tr><td width="28%" style="font-size:7.5pt;color:'.$muted.'">'.e($label).'</td><td width="72%" align="right" style="font-size:7.5pt"><b>'.e($value).'</b></td></tr>';
        $html.='</table><br><b style="font-size:7pt;color:'.$muted.'">CUSTOMER &amp; DELIVERY</b><br>'.$customer.'<br><table cellpadding="4" width="100%"><thead><tr><th width="75%" style="'.$dashed.'font-size:7pt;color:'.$muted.'"><b>'.($credit?'CREDITED ITEMS':'YOUR ORDER').'</b></th><th width="25%" align="right" style="'.$dashed.'font-size:7pt;color:'.$muted.'"><b>AMOUNT</b></th></tr></thead><tbody>';
        foreach($lines as $line)$html.='<tr><td width="75%" style="'.$rule.'"><b style="font-size:12pt">'.e($line['name']).'</b><br><span style="font-size:7.5pt;color:'.$muted.'">'.$line['detail'].'</span></td><td width="25%" align="right" style="'.$rule.'">₹'.e($line['amount']).'</td></tr>';
        $html.='</tbody></table><br><table cellpadding="3" width="100%">';
        foreach($totals as $label=>$amount)$html.='<tr><td width="75%">'.e($label).'</td><td width="25%" align="right"><b>₹'.e($amount).'</b></td></tr>';
        $html.='</table>';$pdf->writeHTML($html,true,false,true,false,'');
        if($pdf->GetY()>255)$pdf->AddPage();$y=$pdf->GetY();$pdf->SetDrawColor(246,198,146);$pdf->SetFillColor(255,241,221);$pdf->SetLineStyle(['width'=>.2,'dash'=>0]);$pdf->RoundedRect(26,$y,158,14,2,'1111','DF');
        $pdf->writeHTMLCell(154,0,28,$y+2,'<table cellpadding="3"><tr><td width="65%" style="font-size:10pt"><b>'.e($totalLabel).'</b></td><td width="35%" align="right" style="font-size:16pt"><b>₹'.e($total).'</b></td></tr></table>',0,1,false,true);
        $pdf->SetY(max($y+17,$pdf->GetY()));
        $after='<p align="center" style="font-size:7.5pt;color:'.$muted.'">'.e($words).'</p>'.$notes;
        if(!$credit)$after.='<h3 align="center" style="font-size:10pt">Thank you for ordering with us!</h3>';
        if(!empty($seller['footer']))$after.='<p align="center" style="font-size:7.5pt">'.nl2br(e($seller['footer'])).'</p>';
        $after.='<p align="center" style="font-size:7pt;color:'.$muted.'">Authorised signatory</p><table width="100%" cellpadding="4" style="border-top:0.5px dashed #cdb79f"><tr><td align="center" style="font-size:7pt;color:'.$muted.'"><b>'.e($seller['name']).'</b> · '.nl2br(e($seller['address']??''));
        if(!empty($seller['state']))$after.='<br>'.e($seller['state']).(!empty($seller['state_code'])?' · State code '.e($seller['state_code']):'');
        if(!empty($seller['fssai_no']))$after.='<br>FSSAI: '.e($seller['fssai_no']);if(!empty($seller['gstin']))$after.='<br>GSTIN: '.e($seller['gstin']);
        $after.='</td></tr></table>';$pdf->writeHTML($after,true,false,true,false,'');$last=$pdf->getPage();$bottom=$pdf->GetY()+5;
        // Frame every page, including long orders that naturally continue.
        for($page=1;$page<=$last;$page++){$pdf->setPage($page);$pdf->SetDrawColor(224,205,186);$pdf->SetLineStyle(['width'=>.25,'dash'=>0]);$pdf->RoundedRect(20,8,170,($page===$last?min(281,max(60,$bottom-8)):273),4,'1111','D');}
        return $pdf->Output('receipt.pdf','S');
    }
    private static function customer(array $buyer):string {
        $address=$buyer['delivery_address']??[];$html='<b style="font-size:14pt">'.e($buyer['name']??'').'</b><br>'.e($buyer['phone']??'');
        foreach(['business_name','billing_address','gstin'] as $key)if(!empty($buyer[$key]))$html.='<br>'.nl2br(e($buyer[$key]));
        if(($address['fulfilment']??'')==='Collection')$html.='<br>Collection';
        $html.='<br><b style="font-size:11pt">'.e(implode(', ',array_unique(array_filter(array_map(fn($k)=>$address[$k]??'', ['line1','line2','landmark','area','city','state','country','pincode']))))).'</b>';
        if(!empty($buyer['delivery_date']))$html.='<br>Delivery: '.e(date('j M Y',strtotime($buyer['delivery_date'])));return $html;
    }
    public static function invoice(array $invoice, ?array $payment=null): string {
        $payment??=['payment_received'=>($invoice['buyer']['payment_status_at_issue']??'paid')!=='unpaid','payment_refunded'=>false,'amount_due'=>$invoice['total'],'settlement_reference'=>$invoice['payment_ref']];
        $bill=ReceiptPresentation::details($invoice,$payment);$seller=$invoice['seller'];$buyer=$invoice['buyer'];
        require_once ANNAM_ROOT.'/resources/vendor/tcpdf/tcpdf.php';
        $pdf=new class extends \TCPDF {
            public string $invoiceNumber='';
            public function Footer(): void {
                $this->SetY(-19);$this->SetDrawColor(120,120,120);$this->Line(10,$this->GetY(),200,$this->GetY());$this->SetY(-17);$this->SetFont('dejavusans','',8);$this->Cell(0,4,'This is a computer-generated invoice; no signature is required.',0,1,'L');$this->SetFont('dejavusans','',7);$this->Cell(0,4,$this->invoiceNumber.' · Page '.$this->getAliasNumPage(),0,0,'R');
            }
        };
        $pdf->invoiceNumber=$invoice['number'];$pdf->SetPrintHeader(false);$pdf->SetPrintFooter(true);$pdf->SetCreator('Annam Foods');$pdf->SetTitle($bill['document_title'].' '.$invoice['number']);$pdf->SetMargins(10,10,10);$pdf->SetAutoPageBreak(true,23);$pdf->SetFont('dejavusans','',9);$pdf->SetTextColor(17,17,17);$pdf->AddPage();
        $money=fn($value)=>'₹'.Money::signedDecimal(Money::signedParse((string)$value));$logo=self::logo((string)($bill['logo_url']??''));
        $business=($logo?'<img src="'.e($logo).'" width="100"><br>':'').'<b style="font-size:13pt">'.e($seller['name']).'</b><br>'.nl2br(e($seller['address']??'')).'<br>'.e($seller['state']??'').(!empty($seller['state_code'])?' · State code '.e($seller['state_code']):'');
        if(!empty($seller['gstin']))$business.='<br>GSTIN: '.e($seller['gstin']);if($bill['tagline'])$business.='<br><span style="font-size:8pt">'.e($bill['tagline']).'</span>';
        $meta='<b>Invoice No: '.e($invoice['number']).'</b><br>Invoice date: '.e(date('d-m-Y',strtotime($invoice['issued_at'])));
        if($bill['is_credit']&&!empty($invoice['original_id']))$meta.='<br>Original bill: '.e($payment['original_number']??'');
        $header='<table cellpadding="4" width="100%" style="border-bottom:0.5px solid #777"><tr><td width="40%" style="font-size:9pt">'.$business.'</td><td width="24%" align="center"><b style="font-size:12pt">'.e($bill['document_title']).'</b>'.($bill['header_cod']?'<br><span style="font-size:11pt;background-color:#e5f2e9;color:#146936"><b> Cash on delivery </b></span>':'').'</td><td width="36%" align="right" style="font-size:8pt">'.$meta.'</td></tr></table>';
        $shipping='<b>'.($bill['collection']?'Collection details':'Shipping address').'</b><br><b style="font-size:12pt">'.e($buyer['name']??'').'</b><br>'.e($buyer['phone']??'');
        if($bill['collection'])$shipping.='<br>Collection';if($bill['address_lines'])$shipping.='<br><b style="font-size:10pt">'.e(implode(', ',$bill['address_lines'])).'</b>';
        if($bill['delivery_date'])$shipping.='<br>'.($bill['collection']?'Collection':'Delivery').': '.e(date('d-m-Y',strtotime($bill['delivery_date'])));
        $billing='<b>Billing address</b><br>';if(!empty($buyer['business_name']))$billing.='<b>'.e($buyer['business_name']).'</b><br>';
        $billing.=!empty($buyer['billing_address'])?'<b style="font-size:10pt">'.nl2br(e($buyer['billing_address'])).'</b>':($bill['collection']&&!$bill['address_lines']?'Not separately provided':'Same as shipping address');
        if(!empty($buyer['gstin']))$billing.='<br>GSTIN: '.e($buyer['gstin']);
        $order='<b>Order No:</b> '.e($buyer['order_no']??'');if(!empty($buyer['slot']))$order.='<br><b>Meal:</b> '.e($buyer['slot']);
        $header.='<table cellpadding="5" width="100%" style="border-bottom:0.5px solid #777"><tr><td width="40%">'.$shipping.'</td><td width="33%">'.$billing.'</td><td width="27%" align="right" style="font-size:8pt">'.$order.'</td></tr></table><br>';
        $pdf->writeHTML($header,true,false,true,false,'');
        $html='<table border="1" cellpadding="5" width="100%"><thead><tr style="background-color:#f1f1f1;font-size:8pt"><th width="50%"><b>'.($bill['is_credit']?'Credited items':'Item').'</b></th><th width="12%" align="center"><b>Quantity</b></th><th width="19%" align="right"><b>Unit price</b></th><th width="19%" align="right"><b>Total</b></th></tr></thead><tbody>';
        foreach($bill['product_lines'] as $line){
            $description='<b style="font-size:11pt">'.e($line['description']).'</b>';
            if($bill['is_credit'])$description.='<br><span style="font-size:8pt">Original order: '.e($buyer['order_no']??'').'</span>';
            if(!empty($line['sac']))$description.='<br><span style="font-size:8pt">SAC / HSN: '.e($line['sac']).'</span>';
            if($line['discount_amount'])$description.='<br><span style="font-size:8pt">Discount: '.e($money(Money::decimal($line['discount_amount']))).'</span>';
            if($bill['tax_registered'])$description.='<br><span style="font-size:8pt">Taxable: '.e($money($line['taxable'])).' · GST '.e($line['tax_rate']).'%: '.e($money($line['tax'])).'</span>';
            $html.='<tr nobr="true"><td width="50%">'.$description.'</td><td width="12%" align="center"><b style="font-size:12pt">'.e($line['quantity']).'</b></td><td width="19%" align="right">'.e($money($line['unit_price'])).'</td><td width="19%" align="right">'.e($money($line['amount'])).'</td></tr>';
        }
        $html.='</tbody></table>';$pdf->writeHTML($html,true,false,true,false,'');
        $totals=[['Subtotal'.($bill['tax_registered']?' (taxable)':''),$bill['items_subtotal']]];
        if($bill['delivery_line'])$totals[]=['Delivery charge'.($bill['tax_registered']?' (taxable)':''),$bill['delivery_amount']];
        if($bill['discount']&&!$bill['is_credit'])$totals[]=['Discount included above',Money::decimal($bill['discount'])];
        if($bill['tax_registered'])foreach(['cgst','sgst','igst'] as $tax)$totals[]=[strtoupper($tax),$invoice[$tax]];
        if(Money::signedParse((string)$invoice['round_off']))$totals[]=['Round off',$invoice['round_off']];
        $totalHtml='<table cellpadding="3" width="100%">';foreach($totals as [$label,$value])$totalHtml.='<tr><td width="56%">'.e($label).'</td><td width="44%" align="right"><b>'.e($money($value)).'</b></td></tr>';
        $label=$bill['is_credit']?'Credit total':($bill['payment_refunded']?'Original total':($bill['payment_received']?'Total paid':'Total payable'));
        $totalHtml.='<tr><td width="56%" style="border-top:0.5px solid #888;font-size:11pt"><b>'.e($label).'</b></td><td width="44%" align="right" style="border-top:0.5px solid #888;font-size:13pt"><b>'.e($money($invoice['total'])).'</b></td></tr></table>';
        $bottom='<table nobr="true" width="100%" cellpadding="0"><tr><td><table cellpadding="4" width="100%"><tr><td width="52%" style="font-size:8pt"><b>In words:</b> '.e($invoice['amount_words']).'</td><td width="48%">'.$totalHtml.'</td></tr></table>';
        $status=$bill['is_credit']?'Credit note issued':($bill['payment_refunded']?'Payment refunded':($bill['payment_received']?'Payment received':($bill['cash_on_delivery']?'Cash on delivery':'UNPAID — payment not received')));
        $text=$bill['header_cod']?'':((!$bill['is_credit']?'<b style="font-size:11pt">Mode of payment: '.e($bill['payment_label']).'</b><br>':'').'<b>'.e($status).'</b>');
        if($bill['issued_unpaid']&&!$bill['payment_received']&&!$bill['payment_refunded'])$text.=($text!==''?'<br>':'').'<b>Amount due: '.e($money($bill['amount_due'])).'</b>';
        if($bill['settlement_reference'])$text.='<br>'.($bill['is_credit']?'Reason':'Reference').': '.e($bill['settlement_reference']);
        $bottom.='<table cellpadding="5" width="100%" style="border-top:0.5px solid #777;border-bottom:0.5px solid #777"><tr><td>'.$text.'</td></tr></table>';
        if($buyer['courier_deferred']??false)$bottom.='<p style="font-size:8pt">Courier charges are payable separately after dispatch.</p>';
        if(($seller['gst_mode']??'')==='composition')$bottom.='<p style="font-size:8pt">Composition taxable person, not eligible to collect tax on supplies.</p>';
        if($bill['bank_rows']){$bottom.='<p><b>Bank details</b><br>';foreach($bill['bank_rows'] as [$label,$value])$bottom.='<b>'.e($label).':</b> '.e($value).'<br>';$bottom.='</p>';}
        if(!empty($seller['fssai_no']))$bottom.='<p style="font-size:8pt">FSSAI: '.e($seller['fssai_no']).'</p>';
        if(!empty($seller['footer']))$bottom.='<p style="font-size:8pt">'.nl2br(e($seller['footer'])).'</p>';
        $bottom.='</td></tr></table>';$pdf->writeHTML($bottom,true,false,true,false,'');return $pdf->Output('invoice.pdf','S');
    }
    public static function summary(array $order,?Store $store=null):string {
        $profile=$store?->db->one('SELECT * FROM tenancy_billingprofile WHERE tenant_id=?',[$store->id()])??[];
        $seller=$profile+['name'=>$profile['legal_name']??$store?->name()??'Annam Foods','tagline'=>$store?->config['tagline']??'','logo_url'=>$store?->config['theme']['billing_logo_url']??($store?->logo()??''),'address'=>''];
        $buyer=['name'=>$order['address']['recipient_name']??'','phone'=>$order['address']['phone']??'','delivery_address'=>$order['address'],'delivery_date'=>$order['delivery_date']??''];$lines=[];
        foreach($order['items'] as $line)$lines[]=['name'=>$line['name'],'detail'=>e($line['quantity'].' × ₹'.$line['unit_price']),'amount'=>$line['line_total']];
        $adjustment=Money::parse($order['total'])-Money::parse($order['subtotal'])-Money::parse($order['delivery_fee']);$totals=['Items subtotal'=>$order['subtotal'],'Delivery charge'=>$order['delivery_fee'],'Tax, discounts & rounding'=>Money::signedDecimal($adjustment)];
        $pending=!in_array($order['payment_status'],['paid','refunded'],true);$notes='<p align="center">Not a tax invoice · No payment receipt implied</p>';
        if($pending)$notes.='<p><b>Payment not received — amount due ₹'.e($order['total']).'</b></p>';
        $notes.='<p align="center" style="font-size:7.5pt;color:#807166">The numbered invoice will be available once issued by the kitchen.</p>';
        return self::receipt($seller,'Order summary · '.$order['order_no'],'ORDER SUMMARY — '.strtoupper(str_replace('_',' ',$order['payment_status'])),['Order reference'=>$order['order_no'],'Order date'=>date('j M Y',strtotime($order['placed_at']))],self::customer($buyer),$lines,$totals,'Order total',$order['total'],Billing::words(Money::parse($order['total'])),$notes,false,'pending');
    }
    public static function test(array $order): string {
        $html='<p>TEST / SIMULATED PAYMENT / NOT AN INVOICE</p><p>No real money collected. No financial invoice number allocated.</p><p>'.e($order['order_no']).' · '.e($order['address']['recipient_name']??'').'</p>';
        foreach($order['items'] as $line)$html.='<p>'.e($line['quantity'].' × '.$line['name'].' — ₹'.$line['line_total']).'</p>';
        $html.='<p>Delivery: ₹'.e($order['delivery_fee']).'<br>Simulated total: ₹'.e($order['total']).'</p>';
        return self::document('TEST receipt — NOT AN INVOICE',$html);
    }
}
