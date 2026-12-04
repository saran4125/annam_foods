<?php
declare(strict_types=1);
namespace Annam;

/** Read-only storefront presentation, always scoped through the current Store. */
final class PublicCatalog {
    private array $categories;
    private array $products;

    public function __construct(private readonly Store $store) {
        $this->categories=$store->categories();
        $this->products=array_values(array_filter($store->items('courier'),fn($item)=>(bool)$item['active']));
    }

    private function family(int $id):array {
        $ids=[$id=>true];$queue=[$id];
        while($queue){$parent=array_shift($queue);foreach($this->categories as $category){
            $child=(int)$category['id'];
            if($category['active']&&(int)$category['parent_id']===$parent&&!isset($ids[$child])){$ids[$child]=true;$queue[]=$child;}
        }}
        return $ids;
    }

    private function count(array $category):int {
        if($category['slug']==='shop')return count($this->products);
        $family=$this->family((int)$category['id']);
        return count(array_filter($this->products,fn($item)=>Catalog::inFamily($item,array_keys($family))));
    }

    public function shelves():array {
        $result=[];
        foreach($this->categories as $category){
            if(!$category['active']||!$category['slug']||($category['parent_id']&&$category['slug']!=='shop'))continue;
            $category['item_count']=$this->count($category);
            if($category['item_count'])$result[]=$category;
        }
        return $result;
    }

    public function children(int $id):array {
        return array_values(array_filter($this->categories,fn($category)=>$category['active']&&$category['slug']&&(int)$category['parent_id']===$id&&$this->count($category)>0));
    }

    public function related(array $item):array {
        if(!$item['category_id'])return [];
        $map=array_column($this->categories,null,'id');$top=$map[$item['category_id']]??null;$seen=[];
        while($top&&$top['parent_id']&&!isset($seen[$top['id']])&&isset($map[$top['parent_id']])){$seen[$top['id']]=true;$top=$map[$top['parent_id']];}
        if(!$top)return [];
        $family=$this->family((int)$top['id']);
        $items=array_values(array_filter($this->products,fn($candidate)=>$candidate['id']!==$item['id']&&$candidate['image']&&isset($family[(int)$candidate['category_id']])));
        usort($items,fn($a,$b)=>[$a['sort'],-$a['sort_priority'],$a['name'],$a['id']]<=>[$b['sort'],-$b['sort_priority'],$b['name'],$b['id']]);
        return array_slice($items,0,4);
    }

    public function numbers():array {
        return array_values(array_filter([
            [array_sum(array_column($this->shelves(),'item_count')),'Pantry products','made in our kitchen','bag'],
            [count(array_filter($this->store->items('scheduled'),fn($item)=>$item['active'])),'Daily dishes','breakfast to dinner','dish'],
            [count($this->shelves()),'Categories','podis to pickles','leaf'],
            [(int)$this->store->db->one('SELECT count(*) AS n FROM delivery_deliveryzone WHERE tenant_id=? AND active',[$this->store->id()])['n'],'Delivery areas','and growing','pin'],
        ],fn($row)=>$row[0]>0));
    }
}
