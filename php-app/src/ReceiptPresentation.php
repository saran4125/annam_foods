<?php
declare(strict_types=1);
namespace Annam;

/** PHP adapter for main:apps/billing/presentation.py; issued values stay frozen. */
final class ReceiptPresentation {
    public static function details(array $invoice,array $payment):array {
        $seller=$invoice['seller'];$buyer=$invoice['buyer'];$address=$buyer['delivery_address']??[];$addressLines=[];$seen=[];
        // Print the entered street address, without appending delivery-zone metadata.
        foreach(['line1','line2','address','street','landmark'] as $key){
            foreach(preg_split('/\R/',trim((string)($address[$key]??''))) as $line){
                $value=trim($line);$fold=mb_strtolower(preg_replace('/\s+/u',' ',$value));
                if($value!==''&&!isset($seen[$fold])){$addressLines[]=$value;$seen[$fold]=true;}
            }
        }
        $pincode=trim((string)($address['pincode']??''));
        if($pincode!==''&&!preg_match('/(?<![\pL\pN])'.preg_quote($pincode,'/').'(?![\pL\pN])/iu',implode(' ',$addressLines)))$addressLines[]=$pincode;
        $billingAddress=trim((string)($buyer['billing_address']??''));$billingLines=$billingAddress!==''?array_values(array_filter(array_map('trim',preg_split('/\R/',$billingAddress)),fn($line)=>$line!=='')):$addressLines;
        $lines=[];$discount=0;foreach($invoice['lines'] as $index=>$line){$entry=$line;$source=$invoice['source_items'][$index]??[];$fallback=($source['name']??null)===($line['description']??'')?($source['meal_key']??$source['meal_label']??''):'';$key=strtolower(trim((string)($line['meal_key']??$fallback)));$entry['meal_label']=['breakfast'=>'Breakfast','lunch'=>'Lunch','dinner'=>'Dinner'][$key]??'';$entry['amount']=Money::decimal(Money::parse($line['taxable'])+Money::parse($line['tax']));$entry['unit_price']=Money::decimal(Money::parse($line['unit_price']));$entry['discount_amount']=Money::parse((string)($line['discount']??'0'));$discount+=$entry['discount_amount'];if(!empty($buyer['order_discount']))$entry['discount_amount']=0;$lines[]=$entry;}
        $logo=image_url($seller['logo_url']??'');if(($seller['logo_url']??'')==='/static/branding/annam-bill-logo.png')$logo='/media/brand/annam-bill-logo.png';
        $products=$lines;$delivery=null;
        if($invoice['kind']!=='credit_note'&&$products&&$products[array_key_last($products)]['description']==='Delivery fee')$delivery=array_pop($products);
        $registered=($seller['gst_mode']??'')==='regular';$field=$registered?'taxable':'amount';
        $subtotal=array_sum(array_map(fn($line)=>Money::parse((string)$line[$field]),$products));
        $bank=is_array($seller['bank_details']??null)?$seller['bank_details']:[];$bankRows=[];
        foreach(['bank_name'=>'Bank','account_holder'=>'Account holder','account_number'=>'Account number','ifsc'=>'IFSC code','swift_code'=>'SWIFT code'] as $key=>$label)if($value=$bank[$key]??$seller[$key]??'')$bankRows[]=[$label,(string)$value];
        $isSummary=$invoice['kind']==='order_summary';
        $title=['order_summary'=>'ORDER SUMMARY','bill'=>'INVOICE','tax_invoice'=>'TAX INVOICE','bill_of_supply'=>'BILL OF SUPPLY','credit_note'=>'CREDIT NOTE'][$invoice['kind']]??'INVOICE';
        return $payment+['is_summary'=>$isSummary,'summary_adjustment'=>$invoice['summary_adjustment']??'0.00','summary_payment_label'=>$invoice['summary_payment_label']??'','header_cod'=>$invoice['payment_mode']==='cod'&&!$payment['payment_received']&&!$payment['payment_refunded']&&$invoice['kind']!=='credit_note','product_lines'=>$products,'delivery_line'=>$delivery,'items_subtotal'=>$isSummary?$invoice['items_subtotal']:Money::decimal($subtotal),'delivery_amount'=>$delivery?Money::decimal(Money::parse((string)$delivery[$field])):'0.00','bank_rows'=>$bankRows,'document_title'=>$title,'logo_url'=>$logo,'tagline'=>$seller['tagline']??'','delivery_date'=>$buyer['delivery_date']??null,'address_lines'=>$addressLines,'billing_address_lines'=>$billingLines,'collection'=>($address['fulfilment']??'')==='Collection','lines'=>$lines,'discount'=>$discount,'payment_label'=>['online'=>'Online payment','manual'=>'Manual payment','cod'=>'Cash on delivery'][$invoice['payment_mode']]??$invoice['payment_mode'],'cash_on_delivery'=>$invoice['payment_mode']==='cod','is_credit'=>$invoice['kind']==='credit_note','tax_registered'=>($seller['gst_mode']??'')==='regular','issued_unpaid'=>($buyer['payment_status_at_issue']??'paid')==='unpaid'];
    }
    public static function amount(string $value):string{return '₹'.Money::decimal(Money::parse($value));}
}
