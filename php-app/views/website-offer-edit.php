<?php declare(strict_types=1); namespace Annam;
$title=$id?'Edit website discount':'New website discount';
$field=fn(string $key)=>is_string($offer[$key]??null)?$offer[$key]:'';
?>
<link rel="stylesheet" href="<?= e(asset_url('related-category-picker.css')) ?>">
<a class="o-crumb" href="/manage/offers/">← Website discounts</a>
<form method="post" class="o-form o-card offer-form">
  <?= csrf() ?>
  <?php if($error): ?><p class="o-flash o-flash-error" role="alert"><?= e($error) ?></p><?php endif; ?>
  <section class="o-grid-form offer-pair">
    <label class="o-field"><span>Discount</span><input name="value" type="number" step="0.01" min="0.01" max="999999.99" required value="<?= e($field('value')) ?>"></label>
    <label class="o-field"><span>Unit</span><select name="kind">
      <option value="percent">%</option>
      <option value="fixed" <?= $field('kind')==='fixed'?'selected':'' ?>>₹ per item</option>
    </select></label>
  </section>
  <section class="o-grid-form" aria-label="Apply discount to">
    <?php foreach(['products'=>['Choose dishes & products','Search dishes or products…',$items],
                    'categories'=>['Choose categories','Search categories…',$categories]] as $key=>[$label,$placeholder,$options]):
      $selected=is_array($offer[$key]??null)?array_map('strval',array_filter($offer[$key],'is_scalar')):[];
      $nameCounts=array_count_values(array_column($options,'name')); ?>
      <fieldset class="rcp-picker" data-subcategory-picker data-picker-empty-label="">
        <div class="rcp-toolbar">
          <button class="o-btn" type="button" data-rcp-open hidden><?= e($label) ?></button>
          <span class="rcp-count" data-rcp-count aria-live="polite"></span>
        </div>
        <div class="rcp-summary" data-rcp-summary></div>
        <dialog open class="rcp-dialog" aria-labelledby="offer-picker-<?= e($key) ?>">
          <div class="rcp-dialog-head"><h2 id="offer-picker-<?= e($key) ?>"><?= e($label) ?></h2>
            <button class="o-btn" type="button" data-rcp-close aria-label="Close picker">×</button>
          </div>
          <input class="rcp-search" type="search" data-subcategory-search placeholder="<?= e($placeholder) ?>" aria-label="<?= e($placeholder) ?>">
          <div class="rcp-grid">
            <?php foreach($options as $option):
              $name=$option['name'];
              if($key==='products'&&$nameCounts[$name]>1){
                  $name.=' · '.(($option['category_name']??'')?:($option['fulfilment']==='courier'?'Shop':'Meal')).' · #'.$option['id'];
              }
            ?>
              <label class="rcp-option" data-rcp-option data-name="<?= e($name) ?>">
                <input type="checkbox" name="<?= e($key) ?>[]" value="<?= e($option['id']) ?>" <?= in_array((string)$option['id'],$selected,true)?'checked':'' ?>>
                <span><?= e($name) ?></span>
              </label>
            <?php endforeach; ?>
          </div>
          <p data-rcp-empty hidden>No matches.</p>
          <div class="rcp-dialog-foot"><button class="o-btn o-btn-primary" type="button" data-rcp-close>Done</button></div>
        </dialog>
      </fieldset>
    <?php endforeach; ?>
  </section>
  <section class="o-grid-form offer-pair" aria-label="Validity dates">
    <label class="o-field"><span>Start date</span><input name="starts_on" type="date" required value="<?= e($field('starts_on')) ?>"></label>
    <label class="o-field"><span>End date</span><input name="ends_on" type="date" required value="<?= e($field('ends_on')) ?>"></label>
  </section>
  <div class="o-form-bar"><a class="o-btn" href="/manage/offers/">Cancel</a><button class="o-btn o-btn-primary" type="submit">Save discount</button></div>
</form>
<script src="<?= e(asset_url('related-category-picker.js')) ?>" defer></script>
