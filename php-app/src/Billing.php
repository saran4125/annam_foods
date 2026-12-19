<?php
declare(strict_types=1);
namespace Annam;

final class Billing {
    public function __construct(private Store $store) {}
    public function get(int $id): array {$invoice=Store::json($this->store->row('billing_invoice',$id),['seller','buyer','lines']);if(!empty($invoice['order_id'])){$order=Store::json($this->store->row('orders_order',(int)$invoice['order_id']),['items']);$invoice['source_items']=$order['items'];$invoice['buyer']['order_no']=OrderReferences::present($this->store,$order)['order_no'];}return $invoice;}
    public function paymentState(array $invoice): array {
        $unpaid=($invoice['buyer']['payment_status_at_issue']??'paid')==='unpaid';
        $credit=$invoice['kind']==='credit_note';
        $order=!empty($invoice['order_id'])?(new Orders($this->store))->get((int)$invoice['order_id']):null;
        $status=$order&&$order['payment_status']==='refunded'?'refunded':($unpaid?($order['payment_status']??'pending'):'paid');
        if($credit)return ['payment_received'=>false,'payment_refunded'=>false,'amount_due'=>'0.00','settlement_reference'=>$invoice['payment_ref'],'original_number'=>!empty($invoice['original_id'])?$this->get((int)$invoice['original_id'])['number']:''];$paid=$status==='paid';$refunded=$status==='refunded';
        $credits=$unpaid?$this->store->db->one("SELECT COALESCE(SUM(total),0) AS total FROM billing_invoice WHERE tenant_id=? AND original_id=? AND kind='credit_note'",[$this->store->id(),$invoice['id']]):null;
        $due=Money::decimal(max(0,Money::parse($invoice['total'])-Money::parse((string)($credits['total']??'0'))));
        return ['payment_received'=>$paid,'payment_refunded'=>$refunded,'amount_due'=>($paid||$refunded)?'0.00':$due,'settlement_reference'=>$unpaid?($paid?($order['payment_reference']??''):''):$invoice['payment_ref']];
    }
    public function timing(): string {return $this->store->db->one('SELECT bill_timing FROM tenancy_billingprofile WHERE tenant_id=?',[$this->store->id()])['bill_timing']??'on_payment';}
    public function forOrder(int $id): ?array {$row=$this->store->db->one("SELECT id FROM billing_invoice WHERE tenant_id=? AND order_id=? AND kind<>'credit_note'",[$this->store->id(),$id]);return $row?$this->get((int)$row['id']):null;}
    public function tryIssue(int $id): ?array {
        try{return $this->issue($id);}catch(HttpError $error){
            $intent=$this->store->db->one('SELECT id FROM payments_paymentintent WHERE tenant_id=? AND order_id=?',[$this->store->id(),$id]);
            if($intent)$this->store->update('payments_paymentintent',$intent['id'],['bill_error'=>'Complete billing settings and review the paid total before issuing.']);return null;
        }
    }
    public function afterPayment(int $id): ?array {
        $order=(new Orders($this->store))->get($id);
        if($order['payment_status']!=='paid'||$order['status']==='cancelled')return null;
        if($existing=$this->forOrder($id))return $existing;
        if($order['channel']==='web'||$this->timing()==='on_payment'||$order['status']==='delivered')return $this->tryIssue($id);
        return null;
    }
    private function allocate(array $profile,string $series): array {
        $fy=InvoiceNumbering::year();
        $this->store->db->rows('INSERT INTO billing_invoicesequence(tenant_id,series,financial_year,next_no) VALUES(?,?,?,1) ON CONFLICT(tenant_id,series,financial_year) DO NOTHING',[$this->store->id(),$series,$fy]);
        $row=$this->store->db->one('SELECT * FROM billing_invoicesequence WHERE tenant_id=? AND series=? AND financial_year=? FOR UPDATE',[$this->store->id(),$series,$fy]);$seq=(int)$row['next_no'];
        $number=Settings::number($profile['number_format'],$profile['invoice_prefix'].($series==='credit'?'C':''),$fy,$seq);
        $this->store->update('billing_invoicesequence',$row['id'],['next_no'=>$seq+1]);return ['number'=>$number,'financial_year'=>$fy,'sequence_no'=>$seq];
    }
    public function codInvoice(int $orderId, string $actor): array {
        return $this->store->db->transaction(function() use ($orderId,$actor) {
            $this->store->lock();
            (new Orders($this->store))->get($orderId,true);
            if($existing=$this->forOrder($orderId))return $existing;
            (new Orders($this->store))->collectOnDelivery($orderId,$actor);
            return $this->issue($orderId,true);
        });
    }
    public function issue(int $orderId, bool $allowUnpaid=false): array {
        return $this->store->db->transaction(function()use($orderId,$allowUnpaid){
            $this->store->lock();$order=(new Orders($this->store))->get($orderId,true);if($existing=$this->forOrder($orderId))return $existing;
            $unpaid=$order['payment_status']!=='paid';if($unpaid&&!$allowUnpaid)throw new HttpError(422,'Payment must be received before issuing a bill.');
            $intent=$this->store->db->one('SELECT id,mode FROM payments_paymentintent WHERE tenant_id=? AND order_id=?',[$this->store->id(),$orderId]);if(($intent['mode']??'')==='test')throw new HttpError(422,'Test payments do not issue real bills.');
            if($unpaid&&($intent||!in_array($order['payment_mode'],['manual','cod'],true)||!in_array($order['payment_status'],['pending','cod_pending'],true)||$order['status']==='cancelled'))throw new HttpError(422,'Only active manual or COD orders can issue an unpaid bill.');
            $profile=$this->store->profile();Settings::validateProfile($profile);$seller=['name'=>$profile['legal_name'],'address'=>$profile['address'],'state'=>$profile['state'],'state_code'=>$profile['state_code'],'gstin'=>$profile['gstin'],'fssai_no'=>$profile['fssai_no'],'gst_mode'=>$profile['gst_mode'],'sac'=>$profile['sac'],'footer'=>$profile['footer'],'logo_url'=>image_url($this->store->config['theme']['billing_logo_url']??'')?:$this->store->logo(),'tagline'=>$this->store->config['tagline']];
            foreach(['gst_mode','prices_include_tax','round_total','delivery_fee_taxable','tax_rate'] as $key)if(array_key_exists($key,$order['pricing']))$profile[$key]=$order['pricing'][$key];
            Settings::validateProfile($profile);$seller['gst_mode']=$profile['gst_mode'];
            $customer=$this->store->row('orders_customer',$order['customer_id']);$slot=$order['slot_id']?$this->store->slot((int)$order['slot_id']):null;
            $buyer=['name'=>$order['address']['recipient_name']??$customer['name'],'phone'=>$order['address']['phone']??$customer['phone'],'delivery_address'=>$order['address'],'order_no'=>$order['order_no'],'channel'=>$order['channel'],'delivery_date'=>$order['delivery_date']??'','slot'=>implode(' + ',array_map('ucfirst',array_values(array_unique(array_filter(array_column($order['items'],'meal_key'))))))?:($slot['label']??''), 'courier_deferred'=>$order['address']['courier_deferred']??false,'gstin'=>'','business_name'=>'','billing_address'=>''];
            if($order['buyer_gst'])$buyer=array_replace($buyer,$order['buyer_gst']);elseif(!$order['pricing'])foreach(['gstin','business_name','billing_address'] as $key)$buyer[$key]=$customer[$key];
            $buyer['payment_status_at_issue']=$unpaid?'unpaid':'paid';
            $regular=$profile['gst_mode']==='regular';$kind=$regular?'tax_invoice':($profile['gst_mode']==='composition'?'bill_of_supply':'bill');
            $interstate=!empty($order['address']['state_code'])&&$order['address']['state_code']!==$profile['state_code'];
            $source=$order['items'];
            $discount=Money::parse($order['discount']);
            $deductions=Pricing::orderDiscounts($source,$discount);
            if($discount&&$order['channel']!=='web')$buyer['order_discount']=$order['discount'];
            $lines=[];$totals=['taxable'=>0,'cgst'=>0,'sgst'=>0,'igst'=>0];
            foreach($source as $index=>$line){
                $gross=Money::parse((string)$line['line_total']);
                $deduction=$deductions[$index];
                $lineSavings=Money::parse((string)($line['discount_amount']??'0'));
                $item=empty($line['item_id'])?null:$this->store->db->one('SELECT tax_rate,sac,fulfilment FROM catalog_menuitem WHERE tenant_id=? AND id=?',[$this->store->id(),$line['item_id']]);
                $rate=$regular?Money::parse((string)($order['pricing']?($line['tax_rate']??$profile['tax_rate']):($item['tax_rate']??$profile['tax_rate']))):0;
                $lines[]=$this->line($line['name'],(int)$line['quantity'],(string)$line['unit_price'],$gross-$deduction,$rate,$deduction+$lineSavings,$line['sac']??(($item['sac']??'')?:$profile['sac']),$profile,$interstate,$totals)+['meal_key'=>$line['meal_key']??(($item['fulfilment']??'')==='courier'?'snacks':($slot['key']??''))];
            }
            $fee=Money::parse($order['delivery_fee']);if($fee)$lines[]=$this->line('Delivery fee',1,$order['delivery_fee'],$fee,$regular&&$profile['delivery_fee_taxable']?Money::parse((string)$profile['tax_rate']):0,0,$profile['sac'],$profile,$interstate,$totals);
            $raw=array_sum($totals);$total=$profile['round_total']?Money::ratio($raw,100)*100:$raw;
            if(!$order['pricing']&&$raw===Money::parse($order['total']))$total=$raw;
            if($total!==Money::parse($order['total']))throw new HttpError(422,'Bill total does not match the saved order. Review tax and rounding settings.');
            $values=['kind'=>$kind,'series'=>'bill','order_id'=>$orderId,'original_id'=>null,'seller'=>json_encode($seller,JSON_THROW_ON_ERROR),'buyer'=>json_encode($buyer,JSON_THROW_ON_ERROR),'lines'=>json_encode($lines,JSON_THROW_ON_ERROR),'round_off'=>Money::signedDecimal($total-$raw),'total'=>Money::decimal($total),'amount_words'=>self::words($total),'payment_mode'=>$order['payment_mode'],'payment_ref'=>($unpaid?'':mb_substr($order['payment_reference']?:$order['external_ref'],0,120)),'pdf'=>'','issued_at'=>date('c'),'sent_customer_at'=>null,'sent_owner_at'=>null]+$this->allocate($profile,'bill');
            $buyer['order_no']=OrderReferences::assign($this->store->db,$this->store->id(),$orderId,$this->store->tenant['slug'],$values['financial_year'],(int)$values['sequence_no']);$values['buyer']=json_encode($buyer,JSON_THROW_ON_ERROR);
            foreach($totals as $key=>$amount)$values[$key]=Money::decimal($amount);$row=$this->store->insert('billing_invoice',$values);if($intent)$this->store->update('payments_paymentintent',$intent['id'],['bill_error'=>'']);return $this->get((int)$row['id']);
        });
    }
    private function line(string $name,int $qty,string $unit,int $gross,int $rate,int $discount,string $sac,array $profile,bool $interstate,array &$totals): array {
        $tax=Money::tax($gross,$rate,(bool)$profile['prices_include_tax']);$cgst=$interstate?0:Money::ratio($tax['tax'],2);$sgst=$interstate?0:$tax['tax']-$cgst;$igst=$interstate?$tax['tax']:0;
        $totals['taxable']+=$tax['base'];$totals['cgst']+=$cgst;$totals['sgst']+=$sgst;$totals['igst']+=$igst;
        return ['description'=>$name,'sac'=>$sac,'quantity'=>$qty,'unit_price'=>$unit,'discount'=>Money::decimal($discount),'taxable'=>Money::decimal($tax['base']),'tax_rate'=>Money::decimal($rate),'tax'=>Money::decimal($tax['tax']),'cgst'=>Money::decimal($cgst),'sgst'=>Money::decimal($sgst),'igst'=>Money::decimal($igst)];
    }
    public function credit(int $invoiceId,int $amount,string $reason): array {
        return $this->store->db->transaction(function()use($invoiceId,$amount,$reason){
            $this->store->lock();$original=$this->get($invoiceId);if($original['kind']==='credit_note')throw new HttpError(422,'Choose an original bill.');$full=Money::parse($original['total']);
            $used=$this->store->db->one('SELECT COALESCE(SUM(total),0) AS total FROM billing_invoice WHERE tenant_id=? AND original_id=?',[$this->store->id(),$invoiceId]);
            if($amount<=0||$amount+Money::parse($used['total'])>$full)throw new HttpError(422,'Credit exceeds the remaining bill value.');
            $values=array_intersect_key($original,array_flip(['seller','buyer','payment_mode','order_id']));$lines=$original['lines'];foreach($lines as &$line)foreach(['taxable','tax','cgst','sgst','igst'] as $key)$line[$key]=Money::decimal(Money::ratio(Money::parse((string)($line[$key]??'0'))*$amount,$full));unset($line);
            $raw=0;foreach(['taxable','cgst','sgst','igst'] as $key){$minor=Money::ratio(Money::parse($original[$key])*$amount,$full);$values[$key]=Money::decimal($minor);$raw+=$minor;}
            $values+=['kind'=>'credit_note','series'=>'credit','original_id'=>$invoiceId,'lines'=>$lines,'round_off'=>Money::signedDecimal($amount-$raw),'total'=>Money::decimal($amount),'amount_words'=>self::words($amount),'payment_ref'=>mb_substr($reason,0,120),'pdf'=>'','issued_at'=>date('c'),'sent_customer_at'=>null,'sent_owner_at'=>null]+$this->allocate($this->store->profile(),'credit');
            foreach(['seller','buyer','lines'] as $key)$values[$key]=json_encode($values[$key],JSON_THROW_ON_ERROR);$row=$this->store->insert('billing_invoice',$values);return $this->get((int)$row['id']);
        });
    }
    public static function words(int $minor): string {
        $ones=['zero','one','two','three','four','five','six','seven','eight','nine','ten','eleven','twelve','thirteen','fourteen','fifteen','sixteen','seventeen','eighteen','nineteen'];$tens=['','','twenty','thirty','forty','fifty','sixty','seventy','eighty','ninety'];
        $small=function(int $n)use($ones,$tens):string{$parts=[];if($n>=100){$parts[]=$ones[intdiv($n,100)].' hundred';$n%=100;}if($n>=20){$parts[]=$tens[intdiv($n,10)];$n%=10;}if($n)$parts[]=$ones[$n];return implode(' ',$parts);};
        $rupees=intdiv($minor,100);$parts=[];foreach([10000000=>'crore',100000=>'lakh',1000=>'thousand'] as $base=>$label){$n=intdiv($rupees,$base);if($n)$parts[]=$small($n).' '.$label;$rupees%=$base;}if($rupees)$parts[]=$small($rupees);$phrase=($parts?implode(' ',$parts):'zero').' rupees';if($minor%100)$phrase.=' and '.$small($minor%100).' paise';return ucwords($phrase).' Only';
    }
}
