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
    public static function invoice(array $invoice, ?array $payment=null): string {
        $payment??=['payment_received'=>($invoice['buyer']['payment_status_at_issue']??'paid')!=='unpaid','payment_refunded'=>false,'amount_due'=>$invoice['total'],'settlement_reference'=>$invoice['payment_ref']];
        $bill=ReceiptPresentation::details($invoice,$payment);$seller=$invoice['seller'];$buyer=$invoice['buyer'];
        require_once ANNAM_ROOT.'/resources/vendor/tcpdf/tcpdf.php';
        $pdf=new class extends \TCPDF {
            public string $invoiceNumber='';
            public function Footer(): void {
                $this->SetY(-13);$this->SetFont('dejavusans','',7);$this->Cell(0,4,$this->invoiceNumber.' · Page '.$this->getAliasNumPage(),0,0,'R');
            }
        };
        $pdf->invoiceNumber=$invoice['number'];$pdf->SetPrintHeader(false);$pdf->SetPrintFooter(true);$pdf->SetCreator('Annam Foods');$pdf->SetTitle($bill['document_title'].' '.$invoice['number']);$pdf->SetMargins(10,10,10);$pdf->SetAutoPageBreak(true,23);$pdf->SetFont('dejavusans','',9);$pdf->setCellHeightRatio(1.5);$pdf->SetTextColor(17,17,17);$pdf->AddPage();
        $money=fn($value)=>'₹'.Money::signedDecimal(Money::signedParse((string)$value));$logo=self::logo((string)($bill['logo_url']??''));
        $business=($logo?'<img src="'.e($logo).'" width="100"><br>':'').'<b style="font-size:13pt">'.e($seller['name']).'</b><br>'.nl2br(e($seller['address']??'')).'<br>'.e($seller['state']??'').(!empty($seller['state_code'])?' · State code '.e($seller['state_code']):'');
        if(!empty($seller['gstin']))$business.='<br>GSTIN: '.e($seller['gstin']);if($bill['tagline'])$business.='<br><span style="font-size:8pt">'.e($bill['tagline']).'</span>';
        $meta='<b>'.($bill['is_summary']?'Order reference: ':'Invoice No: ').e($invoice['number']).'</b><br>'.($bill['is_summary']?'Order date: ':'Invoice date: ').e(date('d-m-Y',strtotime($invoice['issued_at'])));
        if($bill['is_summary'])$meta='<b>Order reference:<br>'.e($invoice['number']).'</b><br>Order date: '.e(date('d-m-Y',strtotime($invoice['issued_at'])));
        if($bill['is_credit']&&!empty($invoice['original_id']))$meta.='<br>Original bill: '.e($payment['original_number']??'');
        $header='<table cellpadding="6" width="100%" style="border-bottom:0.5px solid #777"><tr><td width="40%" style="font-size:9pt">'.$business.'</td><td width="24%" align="center"><b style="font-size:12pt">'.e($bill['document_title']).'</b>'.($bill['header_cod']?'<br><span style="font-size:11pt;background-color:#e5f2e9;color:#146936"><b> Cash on delivery </b></span>':'').'</td><td width="36%" align="right" style="font-size:8pt">'.$meta.'</td></tr></table>';
        $shipping='<b>'.($bill['collection']?'Collection details':'Shipping address').'</b><br><b style="font-size:12pt">'.e($buyer['name']??'').'</b><br>'.e($buyer['phone']??'');
        if($bill['collection'])$shipping.='<br>Collection';if($bill['address_lines'])$shipping.='<br><b style="font-size:10pt">'.implode('<br>',array_map(__NAMESPACE__.'\\e',$bill['address_lines'])).'</b>';
        if($bill['delivery_date'])$shipping.='<br>'.($bill['collection']?'Collection':'Delivery').': '.e(date('d-m-Y',strtotime($bill['delivery_date'])));
        $billing='<b>Billing address</b><br>';
        if(!empty($buyer['business_name'])||!empty($buyer['name']))$billing.='<b style="font-size:12pt">'.e(($buyer['business_name']??'')?:($buyer['name']??'')).'</b><br>';
        if(!empty($buyer['phone']))$billing.=e($buyer['phone']).'<br>';
        $billing.=$bill['billing_address_lines']?'<b style="font-size:10pt">'.implode('<br>',array_map(__NAMESPACE__.'\\e',$bill['billing_address_lines'])).'</b>':($bill['collection']?'Collection / takeaway':'Not provided');
        if(!empty($buyer['gstin']))$billing.='<br>GSTIN: '.e($buyer['gstin']);
        $order='<b>Order No:</b> '.e($buyer['order_no']??'');if(!empty($buyer['slot']))$order.='<br><b>Meal:</b> '.e($buyer['slot']);
        $header.='<table cellpadding="8" width="100%" style="border-bottom:0.5px solid #777"><tr><td width="40%">'.$shipping.'</td><td width="33%">'.$billing.'</td><td width="27%" align="right" style="font-size:8pt">'.$order.'</td></tr></table><br>';
        $pdf->writeHTML($header,true,false,true,false,'');
        $html='<table border="1" cellpadding="8" width="100%"><thead><tr style="background-color:#f1f1f1;font-size:8pt"><th width="50%"><b>'.($bill['is_credit']?'Credited items':'Item').'</b></th><th width="12%" align="center"><b>Quantity</b></th><th width="19%" align="right"><b>Unit price</b></th><th width="19%" align="right"><b>Total</b></th></tr></thead><tbody>';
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
        if(Money::signedParse((string)$bill['summary_adjustment']))$totals[]=['Tax, discounts & rounding',$bill['summary_adjustment']];
        if(Money::signedParse((string)$invoice['round_off']))$totals[]=['Round off',$invoice['round_off']];
        $totalHtml='<table cellpadding="5" width="100%">';foreach($totals as [$label,$value])$totalHtml.='<tr><td width="56%">'.e($label).'</td><td width="44%" align="right"><b>'.e($money($value)).'</b></td></tr>';
        $label=$bill['is_summary']?'Order total':($bill['is_credit']?'Credit total':($bill['payment_refunded']?'Original total':($bill['payment_received']?'Total paid':'Total payable')));
        $totalHtml.='<tr><td width="56%" style="border-top:0.5px solid #888;font-size:11pt"><b>'.e($label).'</b></td><td width="44%" align="right" style="border-top:0.5px solid #888;font-size:13pt"><b>'.e($money($invoice['total'])).'</b></td></tr></table>';
        $bottom='<table nobr="true" width="100%" cellpadding="0"><tr><td><table cellpadding="4" width="100%"><tr><td width="52%" style="font-size:8pt"><b>In words:</b> '.e($invoice['amount_words']).'</td><td width="48%">'.$totalHtml.'</td></tr></table>';
        $status=$bill['is_summary']?$bill['summary_payment_label']:($bill['is_credit']?'Credit note issued':($bill['payment_refunded']?'Payment refunded':($bill['payment_received']?'Payment received':($bill['cash_on_delivery']?'Cash on delivery':'UNPAID — payment not received'))));
        $text=$bill['header_cod']?'':((!$bill['is_credit']?'<b style="font-size:11pt">Mode of payment: '.e($bill['payment_label']).'</b><br>':'').'<b>'.e($status).'</b>');
        if($bill['issued_unpaid']&&!$bill['payment_received']&&!$bill['payment_refunded'])$text.=($text!==''?'<br>':'').'<b>Amount due: '.e($money($bill['amount_due'])).'</b>';
        if($bill['settlement_reference'])$text.='<br>'.($bill['is_credit']?'Reason':'Reference').': '.e($bill['settlement_reference']);
        $bottom.='<table cellpadding="8" width="100%" style="border-top:0.5px solid #777;border-bottom:0.5px solid #777"><tr><td>'.$text.'</td></tr></table>';
        if($buyer['courier_deferred']??false)$bottom.='<p style="font-size:8pt">Courier charges are payable separately after dispatch.</p>';
        if(($seller['gst_mode']??'')==='composition')$bottom.='<p style="font-size:8pt">Composition taxable person, not eligible to collect tax on supplies.</p>';
        if($bill['bank_rows']){$bottom.='<p><b>Bank details</b><br>';foreach($bill['bank_rows'] as [$label,$value])$bottom.='<b>'.e($label).':</b> '.e($value).'<br>';$bottom.='</p>';}
        if(!empty($seller['fssai_no']))$bottom.='<p style="font-size:8pt">FSSAI: '.e($seller['fssai_no']).'</p>';
        if($bill['is_summary'])$bottom.='<p style="font-size:8pt">Order summary — not a tax invoice. This summary does not confirm payment. The numbered invoice will be available once issued by the kitchen.</p>';
        if(!empty($seller['footer']))$bottom.='<p style="font-size:8pt">'.nl2br(e($seller['footer'])).'</p>';
        $bottom.='</td></tr></table>';$pdf->writeHTML($bottom,true,false,true,false,'');return $pdf->Output('invoice.pdf','S');
    }
    public static function summary(array $order,?Store $store=null):string {
        $profile=$store?->db->one('SELECT * FROM tenancy_billingprofile WHERE tenant_id=?',[$store->id()])??[];
        $seller=array_replace($profile,['name'=>$profile['legal_name']??$store?->name()??'Annam Foods','gst_mode'=>'unregistered','tagline'=>$store?->config['tagline']??'','logo_url'=>$store?->config['theme']['billing_logo_url']??($store?->logo()??'')]);
        $buyer=['name'=>$order['address']['recipient_name']??'','phone'=>$order['address']['phone']??'','delivery_address'=>$order['address'],'delivery_date'=>$order['delivery_date']??'','order_no'=>$order['order_no'],'slot'=>implode(' + ',array_map('ucfirst',array_unique(array_filter(array_column($order['items'],'meal_key')))))] + ($order['buyer_gst']??[]);
        $lines=[];foreach($order['items'] as $line)$lines[]=['description'=>$line['name'],'quantity'=>$line['quantity'],'unit_price'=>$line['unit_price'],'taxable'=>$line['line_total'],'tax'=>'0.00','discount'=>'0.00','sac'=>$line['sac']??''];
        $lines[]=['description'=>'Delivery fee','quantity'=>1,'unit_price'=>$order['delivery_fee'],'taxable'=>$order['delivery_fee'],'tax'=>'0.00','discount'=>'0.00','sac'=>''];
        $paid=$order['payment_status']==='paid';$refunded=$order['payment_status']==='refunded';
        $document=['kind'=>'order_summary','number'=>$order['order_no'],'issued_at'=>$order['placed_at'],'seller'=>$seller,'buyer'=>$buyer,'lines'=>$lines,'total'=>$order['total'],'items_subtotal'=>$order['subtotal'],'round_off'=>'0.00','payment_mode'=>$order['payment_mode'],'amount_words'=>Billing::words(Money::parse($order['total'])),'summary_adjustment'=>Money::signedDecimal(Money::parse($order['total'])-Money::parse($order['subtotal'])-Money::parse($order['delivery_fee'])),'summary_payment_label'=>'Payment status: '.BillingPortal::paymentLabel($order['payment_status'])];
        return self::invoice($document,['issued_unpaid'=>true,'payment_received'=>$paid,'payment_refunded'=>$refunded,'amount_due'=>$paid||$refunded?'0.00':$order['total'],'settlement_reference'=>'']);
    }
    public static function test(array $order): string {
        $html='<p>TEST / SIMULATED PAYMENT / NOT AN INVOICE</p><p>No real money collected. No financial invoice number allocated.</p><p>'.e($order['order_no']).' · '.e($order['address']['recipient_name']??'').'</p>';
        foreach($order['items'] as $line)$html.='<p>'.e($line['quantity'].' × '.$line['name'].' — ₹'.$line['line_total']).'</p>';
        $html.='<p>Delivery: ₹'.e($order['delivery_fee']).'<br>Simulated total: ₹'.e($order['total']).'</p>';
        return self::document('TEST receipt — NOT AN INVOICE',$html);
    }
}
