<?php declare(strict_types=1); namespace Annam;
$prefix='areas['.$index.']'; $selected=$area['slot_keys']??[]; if(is_string($selected))$selected=json_decode($selected,true)?:[];
?>
<section class="zone-row" data-zone-row><div class="zone-row-head"><h3 data-zone-number>Area</h3><?php if(empty($area['id'])):?><button type="button" class="o-btn" data-zone-remove>Remove area</button><?php endif;?></div>
<input type="hidden" name="<?= e($prefix) ?>[id]" value="<?= e($area['id']??'') ?>">
<div class="o-grid-form">
<label class="o-field"><span>Area name *</span><input name="<?= e($prefix) ?>[area_name]" value="<?= e($area['area_name']??'') ?>" maxlength="120" required></label>
<label class="o-field"><span>Delivery charge (₹) *</span><input type="number" min="0" max="99999.99" step="0.01" name="<?= e($prefix) ?>[delivery_fee]" value="<?= e($area['delivery_fee']??'0') ?>" required></label>
<label class="o-field"><span>Minimum order (₹) *</span><input type="number" min="0" step="0.01" name="<?= e($prefix) ?>[min_order]" value="<?= e($area['min_order']??'0') ?>" required></label>
<fieldset class="o-field o-field-wide"><legend>Meals delivered here</legend><div class="o-daypicker"><?php foreach(['breakfast'=>'Breakfast','lunch'=>'Lunch','dinner'=>'Dinner','snacks'=>'Shop products']+array_combine($selected,$selected) as $meal=>$label):?><label class="o-choice-toggle"><input type="checkbox" name="<?= e($prefix) ?>[slot_keys][]" value="<?= e($meal) ?>" <?= in_array($meal,$selected,true)?'checked':'' ?>><span class="o-switch-ui" aria-hidden="true"><i></i></span><span class="o-choice-label"><?= e($label) ?></span></label><?php endforeach;?></div><small>Leave all unticked to deliver every meal here.</small></fieldset>
<label class="o-check"><input type="checkbox" name="<?= e($prefix) ?>[active]" value="1" <?= !empty($area['active'])?'checked':'' ?>><span class="o-switch-ui" aria-hidden="true"><i></i></span><span class="o-toggle-copy"><b>Delivering</b></span></label>
</div></section>
