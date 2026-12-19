<?php
declare(strict_types=1);
namespace Annam;

final class Pricing {
    public static function totals(array $lines,int $fee,array $profile,int $discount=0): array {
        $regular=$profile['gst_mode']==='regular';$subtotal=$tax=$extra=0;
        $deductions=self::orderDiscounts($lines,$discount);
        foreach($lines as $index=>&$line) {
            $rate=$regular?Money::parse((string)($line['tax_rate']??$profile['tax_rate'])):0;
            $line['tax_rate']=Money::decimal($rate);$line['sac']=$line['sac']??$profile['sac'];
            $gross=Money::parse((string)$line['line_total']);$subtotal+=$gross;
            $amount=Money::tax($gross-$deductions[$index],$rate,(bool)$profile['prices_include_tax']);$tax+=$amount['tax'];
            if(!$profile['prices_include_tax']) $extra+=$amount['tax'];
        }unset($line);
        $feeTax=Money::tax($fee,$regular&&$profile['delivery_fee_taxable']?Money::parse((string)$profile['tax_rate']):0,(bool)$profile['prices_include_tax']);
        $tax+=$feeTax['tax'];if(!$profile['prices_include_tax']) $extra+=$feeTax['tax'];
        $raw=$subtotal-$discount+$fee+$extra;$total=$profile['round_total']?Money::ratio($raw,100)*100:$raw;
        if($total<=0||$total>=10000000000) throw new HttpError(422,'Order total must be positive and below ₹10 crore.');
        $settings=array_intersect_key($profile,array_flip(['gst_mode','prices_include_tax','round_total','delivery_fee_taxable','tax_rate']));
        return ['lines'=>$lines,'subtotal'=>$subtotal,'discount'=>$discount,'delivery_fee'=>$fee,'tax'=>$tax,'extra_tax'=>$extra,'round_off'=>$total-$raw,'total'=>$total,'pricing'=>$settings];
    }
    public static function orderDiscounts(array $lines,int $discount):array {
        $amounts=array_map(fn($line)=>Money::parse((string)$line['line_total']),$lines);
        $subtotal=$outstanding=array_sum($amounts);
        if($discount<0||$discount>$subtotal)throw new HttpError(422,'The order discount cannot exceed the items subtotal.');
        $remaining=$discount;
        $deductions=[];
        foreach($amounts as $index=>$gross){
            $outstanding-=$gross;
            $proportion=$subtotal?Money::ratio($discount*$gross,$subtotal):0;
            $deductions[$index]=min($gross,$remaining,max($proportion,$remaining-$outstanding));
            $remaining-=$deductions[$index];
        }
        return $deductions;
    }
    public static function line(array $item,int $quantity,?string $price=null): array {
        if($quantity<1||$quantity>999) throw new HttpError(422,'Quantity must be between 1 and 999.');
        $unit=Money::parse($price??$item['price']);
        return ['category_id'=>$item['category_id']??null,'category_name'=>$item['category_name']??'','item_id'=>(int)$item['id'],'name'=>$item['name'],'quantity'=>$quantity,'unit_price'=>Money::decimal($unit),'line_total'=>Money::decimal($unit*$quantity),'is_veg'=>(bool)$item['is_veg'],'tax_rate'=>$item['tax_rate'],'sac'=>$item['sac']?:null];
    }
}
