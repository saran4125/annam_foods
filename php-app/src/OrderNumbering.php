<?php
declare(strict_types=1);
namespace Annam;

/** One counter per store; callers create the order in the enclosing transaction. */
final class OrderNumbering {
    public static function allocate(Store $store):string {
        return $store->db->transaction(function()use($store){
            $store->lock();$prefix=strtoupper(substr($store->tenant['slug'],0,10));
            $counter=$store->db->one('SELECT * FROM orders_ordersequence WHERE tenant_id=? FOR UPDATE',[$store->id()]);
            if(!$counter){
                $start=(int)$store->db->one('SELECT COUNT(*) AS n FROM orders_order WHERE tenant_id=?',[$store->id()])['n']+1;
                foreach($store->db->rows('SELECT order_no FROM orders_order WHERE tenant_id=? AND order_no LIKE ?',[$store->id(),$prefix.'-%']) as $row)if(preg_match('/^'.preg_quote($prefix,'/').'-([0-9]+)$/D',$row['order_no'],$m))$start=max($start,(int)$m[1]+1);
                $counter=$store->insert('orders_ordersequence',['next_no'=>$start]);
            }
            $value=max(1,(int)$counter['next_no']);
            do{$number=$prefix.'-'.str_pad((string)$value,5,'0',STR_PAD_LEFT);if(!$store->db->one('SELECT id FROM orders_order WHERE tenant_id=? AND order_no=?',[$store->id(),$number]))break;$value++;}while(true);
            $store->update('orders_ordersequence',(int)$counter['id'],['next_no'=>$value+1]);
            return $number;
        });
    }
}
