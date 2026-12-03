<?php
declare(strict_types=1);
namespace Annam;

/** Invoice-linked public numbers retain the original stored booking reference. */
final class OrderReferences {
    public static function present(Store $store,array $order):array {
        $order['original_order_no']=$order['original_order_no']??$order['order_no'];
        $order['order_no']=($order['invoice_order_no']??'')?:strtoupper(substr($store->tenant['slug'],0,10)).'-P'.str_pad((string)$order['id'],5,'0',STR_PAD_LEFT);
        return $order;
    }
    public static function assign(Database $db,int $tenant,int $order,string $slug,string $fy,int $sequence):string {
        $prefix=strtoupper(substr($slug,0,10));$reference=$prefix.'-'.str_pad((string)$sequence,5,'0',STR_PAD_LEFT);
        if($db->one('SELECT id FROM orders_order WHERE tenant_id=? AND invoice_order_no=? AND id<>?',[$tenant,$reference,$order]))$reference=$prefix.'-'.$fy.'-'.str_pad((string)$sequence,5,'0',STR_PAD_LEFT);
        $db->rows('UPDATE orders_order SET invoice_order_no=? WHERE tenant_id=? AND id=?',[$reference,$tenant,$order]);return $reference;
    }
    public static function backfill(Database $db):void {
        $db->transaction(function()use($db){
            $tenants=$db->rows("SELECT DISTINCT t.id,t.slug FROM tenancy_tenant t JOIN orders_order o ON o.tenant_id=t.id JOIN billing_invoice i ON i.order_id=o.id AND i.tenant_id=o.tenant_id AND i.kind<>'credit_note' WHERE o.invoice_order_no=''");
            foreach($tenants as $tenant){$db->one('SELECT id FROM tenancy_tenant WHERE id=? FOR UPDATE',[$tenant['id']]);$rows=$db->rows("SELECT o.id,i.financial_year,i.sequence_no FROM orders_order o JOIN billing_invoice i ON i.order_id=o.id AND i.tenant_id=o.tenant_id AND i.kind<>'credit_note' WHERE o.tenant_id=? AND o.invoice_order_no='' ORDER BY i.financial_year,i.sequence_no,i.id",[$tenant['id']]);foreach($rows as $row)self::assign($db,(int)$tenant['id'],(int)$row['id'],$tenant['slug'],$row['financial_year'],(int)$row['sequence_no']);}
        });
    }
    public static function pendingId(Store $store,string $query):?int {
        return preg_match('/^'.preg_quote(strtoupper(substr($store->tenant['slug'],0,10)),'/').'-P([0-9]+)$/Di',$query,$m)?(int)$m[1]:null;
    }
}
