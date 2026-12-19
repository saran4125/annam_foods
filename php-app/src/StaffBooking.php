<?php
declare(strict_types=1);
namespace Annam;

final class StaffBooking {
    public function __construct(private Store $store){}
    public function create(array $input,string $actor):array {
        $name=trim((string)($input['name']??''));if(!$name||mb_strlen($name)>120)throw new HttpError(422,'Enter the customer name.');
        $country=trim((string)($input['country']??'India'))?:'India';
        $selection=(string)($input['zone_id']??'');$method=$input['fulfilment_method']??'';
        if(in_array($selection,['collection','courier'],true))$method=$selection;
        $collection=$method==='collection'&&(!$selection||$selection==='collection');
        $details=['name'=>$name,'phone'=>Orders::phone((string)($input['phone']??''),$country),'email'=>'','payment_method'=>$input['payment_method']??'manual','line1'=>trim((string)($input['address']??'')),'country'=>$country,'state'=>trim((string)($input['state']??'Tamil Nadu')),'city'=>trim((string)($input['city']??'')),'pincode'=>trim((string)($input['postal_code']??'')),'zone_id'=>ctype_digit($selection)&&((int)$selection)>0?(int)$selection:null,'collection'=>$collection];
        if(!in_array($details['payment_method'],['manual','cod'],true)||mb_strlen($details['line1'])>2000)throw new HttpError(422,'Check the payment method and address.');
        $channel=$input['channel']??'manual';if(!in_array($channel,['manual','whatsapp'],true))throw new HttpError(422,'Choose a valid booking channel.');
        $token=$input['token']??'';if(!is_string($token)||!preg_match('/^[a-f0-9]{32}$/D',$token)||!isset($_SESSION['staff_tokens'][$token]))throw new HttpError(422,'Reload the booking form before submitting.');
        return $this->store->db->transaction(function()use($input,$actor,$details,$channel,$token,$method,$selection){
            $this->store->lock();$orders=new Orders($this->store);$existing=$this->store->db->one('SELECT id FROM orders_order WHERE tenant_id=? AND external_ref=?',[$this->store->id(),'billing:'.$token]);if($existing)return $orders->get((int)$existing['id']);
            if(!$details['zone_id']&&!$details['collection']&&$method!=='courier')throw new HttpError(422,'Select a delivery area or explicitly choose collection / takeaway.');
            if($details['zone_id']&&in_array($method,['collection','courier'],true))throw new HttpError(422,'Choose one delivery area or collection method.');
            $lines=[];$lineIndexes=[];$keys=[];$quantities=$input['quantities']??[];if(!is_array($quantities)||count($quantities)>10000)throw new HttpError(422,'Choose valid items.');
            $entries=[];
            if(isset($input['booking_lines'])){
                if(!is_array($input['booking_lines'])||count($input['booking_lines'])>50)throw new HttpError(422,'Choose 1 to 50 item rows.');
                $entries=$input['booking_lines'];
            }else foreach($quantities as $id=>$raw)$entries[]=['item'=>$id,'quantity'=>$raw,'meal'=>$input['meals'][$id]??null];
            foreach($entries as $entry){if(!is_array($entry)||!is_scalar($entry['item']??null))throw new HttpError(422,'Choose valid items.');$id=$entry['item']??'';$raw=$entry['quantity']??'';if(!ctype_digit((string)$id)||!is_scalar($raw))throw new HttpError(422,'Choose valid quantities.');if($raw===''||$raw==='0')continue;$q=filter_var($raw,FILTER_VALIDATE_INT);if($q===false||$q<1||$q>999)throw new HttpError(422,'Use quantities from 1 to 999.');$item=$this->store->item((int)$id);if(!$item['active']||($item['fulfilment']==='courier'&&!($item['in_stock']??true)))throw new HttpError(422,'An item is unavailable.');
                $assigned=(new Catalog($this->store))->meals($item);
                $meal=($entry['meal']??null)?:($item['fulfilment']==='courier'?'snacks':(count($assigned)===1?$assigned[0]:'unclassified'));
                if(!in_array($meal,['breakfast','lunch','dinner','snacks','unclassified'],true)||($item['fulfilment']==='courier'&&$meal!=='snacks')||($item['fulfilment']==='scheduled'&&$assigned&&!in_array($meal,$assigned,true)))throw new HttpError(422,'Choose the correct food category for each item.');
                $lineKey=$id.':'.$meal;$index=$lineIndexes[$lineKey]??count($lines);$quantity=isset($lineIndexes[$lineKey])?(int)$lines[$index]['quantity']+$q:$q;$line=Pricing::line($item,$quantity);$line['meal_key']=$meal;$line['meal_label']=ucfirst($meal);$lineIndexes[$lineKey]=$index;$lines[$index]=$line;if($meal!=='unclassified')$keys[]=$meal;
            }
            if(!$lines||count($lines)>50)throw new HttpError(422,'Choose 1 to 50 items.');CategoryOrders::validate($this->store,array_column($lines,'item_id'));Delivery::combination($keys);
            $subtotal=array_sum(array_map(fn($l)=>Money::parse($l['line_total']),$lines));$fee=0;$zone=[];$deferred=false;
            if($method==='courier'){
                if(array_values(array_unique($keys))!==['snacks']||!$details['line1']||!$details['city'])throw new HttpError(422,'Courier orders require only Snacks, a delivery address and city.');
                $delivery=(new Delivery($this->store))->snacks($details,$subtotal);if(!$delivery['deferred'])throw new HttpError(422,'Select the approved local delivery area.');$deferred=true;$zone=$delivery['zone'];
            }elseif($details['zone_id']){
                if(!$details['line1']||in_array('unclassified',array_column($lines,'meal_key'),true))throw new HttpError(422,'Enter an address and food category for each meal.');
                $selected=$this->store->db->one('SELECT pincode FROM delivery_deliveryzone WHERE tenant_id=? AND id=? AND active',[$this->store->id(),$details['zone_id']])??throw new HttpError(422,'Choose an active delivery area.');$details['pincode']=$selected['pincode'];$delivery=(new Delivery($this->store))->local($details['pincode'],$keys,$subtotal,$details['zone_id']);$zone=$delivery['zone'];$fee=$delivery['fee'];
            }
            $slot=count(array_unique($keys))===1?$this->store->db->one('SELECT * FROM catalog_slot WHERE tenant_id=? AND key=?',[$this->store->id(),$keys[0]]):null;
            if(empty($input['delivery_date']))throw new HttpError(422,'Choose a delivery date before saving the booking.');
            $date=Store::date((string)$input['delivery_date']);
            $rawDiscount=$input['discount']??'';
            if(!is_string($rawDiscount))throw new HttpError(422,'Enter a valid order discount in rupees.');
            $discount=Money::parse(trim($rawDiscount)?:'0');
            if($discount>99999999)throw new HttpError(422,'The order discount cannot exceed ₹9,99,999.99.');
            $quote=Pricing::totals($lines,$fee,$this->store->profile(),$discount)+['zone'=>$zone,'kind'=>$deferred?'courier':'scheduled','slot'=>$slot,'date'=>$date,'courier_deferred'=>$deferred];
            return $orders->create($quote,$details,'billing:'.$token,$channel,$actor);
        });
    }
}
