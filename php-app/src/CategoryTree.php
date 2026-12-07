<?php
declare(strict_types=1);
namespace Annam;

/** Change nesting links without duplicating categories or moving their products. */
final class CategoryTree {
    public function __construct(private Store $store) {}
    public function setChildren(int $parent, mixed $selected):void {
        if(!is_array($selected))throw new HttpError(422,'Choose valid subcategories.');
        $this->store->db->transaction(function()use($parent,$selected){
            $this->store->lock();$rows=$this->store->categories();$parents=[];
            foreach($rows as $row)$parents[(int)$row['id']]=$row['parent_id']?(int)$row['parent_id']:null;
            if(!array_key_exists($parent,$parents))throw new HttpError(422,'Choose a category from this store.');
            foreach($parents as $id=>$value)if($value===$parent)$parents[$id]=null;
            foreach($selected as $id){
                if(!is_scalar($id)||!ctype_digit((string)$id)||!array_key_exists((int)$id,$parents))throw new HttpError(422,'Choose subcategories from this store.');
                $parents[(int)$id]=$parent;
            }
            foreach(array_keys($parents) as $start){$seen=[];$node=$start;while($node!==null){if(isset($seen[$node]))throw new HttpError(422,'A category cannot contain itself or one of its ancestors.');$seen[$node]=true;$node=$parents[$node]??null;}}
            foreach($rows as $row)if(($row['parent_id']?(int)$row['parent_id']:null)!==$parents[(int)$row['id']])$this->store->db->rows('UPDATE catalog_menucategory SET parent_id=? WHERE tenant_id=? AND id=?',[$parents[(int)$row['id']],$this->store->id(),$row['id']]);
        });
    }
}
