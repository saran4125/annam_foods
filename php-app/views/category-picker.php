<?php declare(strict_types=1); namespace Annam;
$title='Select existing items';$subtitle='Add dishes and products to '.$category['name'];$actions='';
?><link rel="stylesheet" href="<?= e(asset_url('category-picker.css')) ?>">
<p><a class="o-crumb" href="<?= e($base) ?>">← <?= e($category['name']) ?></a></p>
<p class="o-catalog-hint">Choose items from your library. Selections stay selected when you switch tabs or search. Items keep their current category and meal assignments.</p>
<?php if($error): ?><p class="o-flash o-flash-error" role="alert"><?= e($error) ?></p><?php endif; ?>
<form method="post" data-category-picker><?= csrf() ?>
<nav class="o-meal-groups cp-tabs" aria-label="Item groups" hidden data-picker-tabs><?php foreach($tabs as $key=>$tab): ?><button type="button" class="o-btn" data-picker-tab="<?= e($key) ?>" aria-pressed="false"><?= e($tab['label']) ?> <span><?= e($tab['count']) ?></span></button><?php endforeach; ?></nav>
<label class="o-search cp-search" hidden data-picker-search-wrap><svg class="o-ic" aria-hidden="true"><use href="#o-search"/></svg><input type="search" data-picker-search placeholder="Search existing items…" aria-label="Search existing items"></label>
<div class="cp-list"><?php foreach($rows as $row):$item=$row['item']; ?><label class="cp-item" data-picker-row data-groups="<?= e(implode(' ',$row['groups'])) ?>" data-name="<?= e($item['name']) ?>"><input type="checkbox" name="items[]" value="<?= e($item['id']) ?>" <?= $row['existing']?'disabled checked':($row['selected']?'checked':'') ?>>
<span class="o-thumb"><?php if($item['image']): ?><img src="<?= e(image_url($item['image'])) ?>" alt="" loading="lazy"><?php else: ?><svg class="o-ic" aria-hidden="true"><use href="#o-image"/></svg><?php endif; ?></span><span class="cp-name"><strong><?= e($item['name']) ?></strong><small><?= e($row['existing']?'Already in this category':($item['category_name']?:'No primary category')) ?><?= !$item['active']?' · Hidden':'' ?></small></span><strong class="cp-price"><?= money($item['price']) ?></strong></label><?php endforeach; ?></div>
<p class="o-muted" data-picker-empty hidden>No items match this tab and search.</p>
<div class="cp-footer"><span aria-live="polite" data-picker-count>Choose items to add</span><a class="o-btn" href="<?= e($base) ?>">Cancel</a><button class="o-btn o-btn-primary" type="submit">Add selected items</button></div></form><script src="<?= e(asset_url('category-picker.js')) ?>" defer></script>
