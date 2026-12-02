<?php
declare(strict_types=1);
namespace Annam;

/** Bill sequence settings use the same store lock as invoice issuance. */
final class InvoiceNumbering {
    public static function year():string {
        $start=(int)date('Y')-((int)date('n')<4?1:0);
        return sprintf('%02d-%02d',$start%100,($start+1)%100);
    }
    public static function next(Store $store):int {
        $fy=self::year();
        $sequence=$store->db->one('SELECT next_no FROM billing_invoicesequence WHERE tenant_id=? AND series=? AND financial_year=?',[$store->id(),'bill',$fy]);
        $issued=$store->db->one('SELECT MAX(sequence_no) AS last_number FROM billing_invoice WHERE tenant_id=? AND series=? AND financial_year=?',[$store->id(),'bill',$fy]);
        return max(1,(int)($sequence['next_no']??1),(int)($issued['last_number']??0)+1);
    }
    /** Caller holds the store lock within the settings transaction. */
    public static function set(Store $store,array $profile,mixed $value,mixed $year=null):void {
        $fy=self::year();
        if($year!==null&&$year!==''&&$year!==$fy)throw new HttpError(422,'The financial year has changed. Reload billing settings before setting a number.');
        if((!is_string($value)&&!is_int($value))||!preg_match('/^[0-9]{1,10}$/D',(string)$value)||(int)$value<1||(int)$value>2147483646)throw new HttpError(422,'Enter a positive whole invoice number.');
        $next=(int)$value;$minimum=self::next($store);
        if($next<$minimum)throw new HttpError(422,'The next invoice number must be at least '.$minimum.'. Numbers cannot be reused or moved backwards.');
        $number=Settings::number($profile['number_format'],$profile['invoice_prefix'],$fy,$next);
        if($store->db->one('SELECT id FROM billing_invoice WHERE tenant_id=? AND number=?',[$store->id(),$number]))throw new HttpError(422,'That invoice number has already been issued. Choose a higher number.');
        $store->db->rows('INSERT INTO billing_invoicesequence(tenant_id,series,financial_year,next_no) VALUES(?,?,?,?) ON CONFLICT(tenant_id,series,financial_year) DO UPDATE SET next_no=excluded.next_no',[$store->id(),'bill',$fy,$next]);
    }
}
