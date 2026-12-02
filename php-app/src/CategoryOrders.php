<?php
declare(strict_types=1);
namespace Annam;

/** Same category membership as the admin library; scoped to the current store. */
final class CategoryOrders {
    public static function groups(Store $store,array $ids):array {
        $ids=array_values(array_unique(array_map('intval',$ids)));$result=array_fill_keys($ids,[]);if(!$ids)return $result;
        $categories=$store->db->rows('SELECT * FROM catalog_menucategory WHERE tenant_id=? AND order_separately=TRUE',[$store->id()]);if(!$categories)return $result;
        $items=$store->db->rows('SELECT * FROM catalog_menuitem WHERE tenant_id=? AND id IN ('.implode(',',array_fill(0,count($ids),'?')).')',[$store->id(),...$ids]);$catalog=new Catalog($store);
        foreach($categories as $category)foreach($items as $item)if($catalog->contains($category,$item))$result[(int)$item['id']][]=['id'=>(int)$category['id'],'name'=>$category['name']];
        return $result;
    }
    public static function validate(Store $store,array $ids):void {
        $ids=array_values(array_unique(array_map('intval',$ids)));if(count($ids)<2)return;
        $groups=self::groups($store,$ids);$rules=[];foreach($groups as $values)foreach($values as $group)$rules[$group['id']]=$group['name'];
        foreach($rules as $id=>$name)foreach($groups as $values)if(!in_array($id,array_column($values,'id'),true))throw new HttpError(422,'“'.$name.'” must be ordered separately. Choose only products from this category, or place a separate order.');
    }
}
