<?php declare(strict_types=1); namespace Annam;
$sort=(string)($_GET['sort']??'featured');if(!in_array($sort,['featured','price','-price','name'],true))$sort='featured';
$title=($category['name']??($query?'Search: '.$query:'Shop')).' · '.$store->name();
$category=$category?array_replace($category,array_values(array_filter($store->categories(),fn($c)=>$c['id']===$category['id']))[0]??[]):null;
$children=$category?$publicCatalog->children((int)$category['id']):[];
?>
<section class="wrap php-shop-page">
<header class="shop-head"><div class="page-intro"><p class="section-kicker"><?= $category?'Shop · shipped to your door':'Made in our kitchen · shipped to your door' ?></p><h1><?= e($category['name']??($query?'Results for “'.$query.'”':'Shop everything')) ?></h1><p><?= e(($category['description']??'')?:'Podis, pakshanams, sweets, pickles and more, made in small batches and packed fresh.') ?></p></div><?php if($category['image']??''):?><div class="shop-head-art" aria-hidden="true"><img src="<?= e(image_url($category['image'])) ?>" alt="" width="320" height="320"></div><?php endif;?></header>

<?php if(!$category):?>
<div class="shelf-bar shop-category-scroll" data-category-scroll><button type="button" class="category-arrow" data-category-prev aria-label="Previous categories" hidden>←</button><nav class="tabs shelf-tabs tabs-scroll" role="list" aria-label="Shop categories"><a role="listitem" class="tab <?= !$category?'on':'' ?>" href="/shop/<?= $query?'?'.e(http_build_query(['q'=>$query])):'' ?>" <?= !$category?'aria-current="page"':'' ?>>All</a><?php foreach($shelves as $cat):$selected=($category['id']??null)===$cat['id']||($category['parent_id']??null)===$cat['id'];?><a role="listitem" class="tab <?= $selected?'on':'' ?>" href="/shop/<?= e($cat['slug']) ?>/" <?= ($category['id']??null)===$cat['id']?'aria-current="page"':'' ?>><?= e($cat['name']) ?> <small><?= e($cat['item_count']) ?></small></a><?php endforeach;?></nav><button type="button" class="category-arrow" data-category-next aria-label="More categories" hidden>→</button></div>
<script src="<?= e(asset_url('category-scroll.js')) ?>" defer></script>
<?php endif;?>

<?php if($category):?><a class="shop-back-link" href="/shop/">← Shop all products</a><?php endif;?>
<?php if($children):?>
<section class="subcategory-section" aria-labelledby="subcategory-heading">
<h2 id="subcategory-heading">Browse subcategories</h2><p>Choose a category to view its products.</p>
<div class="subcategory-grid"><?php foreach($children as $child):?>
<a class="subcategory-card" href="/shop/<?= e($child['slug']) ?>/">
<?php if($child['image']):?><img class="subcategory-image" src="<?= e(image_url($child['image'])) ?>" alt="" width="80" height="80" loading="lazy"><?php else:?><span class="subcategory-image subcategory-placeholder" aria-hidden="true"><?= e(mb_substr($child['name'],0,1)) ?></span><?php endif;?>
<span class="subcategory-copy"><strong><?= e($child['name']) ?></strong><span class="subcategory-action">View products <span aria-hidden="true">→</span></span></span></a>
<?php endforeach;?></div></section>
<?php endif;?>
<form class="shop-tools" method="get"><label class="shop-search"><svg class="ic" aria-hidden="true"><use href="#i-search"/></svg><input type="search" name="q" value="<?= e($query) ?>" placeholder="Search <?= $category?e(mb_strtolower($category['name'])):'the shop' ?>…" aria-label="Search"></label><p class="shop-count" aria-live="polite"><?= e($total) ?> item<?= $total===1?'':'s' ?></p><label class="shop-sort"><span>Sort</span><select name="sort" aria-label="Sort products" data-public-autosubmit><?php foreach(['featured'=>'Display order','price'=>'Price: low to high','-price'=>'Price: high to low','name'=>'Name'] as $value=>$label):?><option value="<?= e($value) ?>" <?= $sort===$value?'selected':'' ?>><?= e($label) ?></option><?php endforeach;?></select></label><noscript><button class="btn">Apply</button></noscript></form>
<?php if($products):?><ul class="dishes products php-product-grid"><?php foreach($products as $product)require __DIR__.'/card.php';?></ul><?php else:?><div class="empty-cart"><span class="empty-mark"><svg class="ic"><use href="#i-search"/></svg></span><p><?= e($query?'Nothing matches “'.$query.'”. Try a shorter word, like “podi” or “halwa”.':'Nothing on this shelf right now.') ?></p><a class="btn" href="/shop/">See everything</a></div><?php endif;?>
<?php if($total>36):?><nav class="shop-pagination" aria-label="Product pages"><?php if($page>1):?><a class="tab page-previous" rel="prev" href="?<?= e(http_build_query(['q'=>$query,'sort'=>$sort,'page'=>$page-1])) ?>">← Previous</a><?php else:?><span class="tab page-previous" aria-disabled="true">← Previous</span><?php endif;?><span class="page-status" aria-live="polite">Page <?= e($page) ?> of <?= e(ceil($total/36)) ?></span><?php if($page<ceil($total/36)):?><a class="tab page-next" rel="next" href="?<?= e(http_build_query(['q'=>$query,'sort'=>$sort,'page'=>$page+1])) ?>">Next →</a><?php else:?><span class="tab page-next" aria-disabled="true">Next →</span><?php endif;?></nav><?php endif;?>
<section class="ship-note"><div><svg class="ic"><use href="#i-truck"/></svg><b>Shipped fresh</b><span>Packed after you order, in small batches.</span></div><div><svg class="ic"><use href="#i-leaf"/></svg><b>Home-style recipes</b><span>No shortcuts, no preservatives we wouldn’t use at home.</span></div><div><svg class="ic"><use href="#i-pin"/></svg><b>Local delivery or courier</b><span>Chennai charges depend on your area. Outside Chennai, courier charges are payable after dispatch.</span></div></section>
</section>
