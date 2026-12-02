package dev.matbutbetter.aimhelper;

import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.rendering.v1.hud.HudElementRegistry;
import net.minecraft.client.Camera;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.resources.Identifier;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.BowItem;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;

import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

public final class AimHelperClient implements ClientModInitializer {
	private static final int MARKER_COLOR = 0xFFFF3030;
	private static final double ARROW_GRAVITY = 0.05;
	private static final double AIR_DRAG = 0.99;
	private static final double WATER_DRAG = 0.6;
	private static final double MAX_TARGET_DISTANCE = 96.0;
	private static final int MAX_FLIGHT_TICKS = 100;
	private static final double ENTITY_HITBOX_PAD = 0.3;

	private long lastUpdateTick = Long.MIN_VALUE;
	private Minecraft lastClient;
	private AimState state;

	@Override
	public void onInitializeClient() {
		HudElementRegistry.addLast(
				Identifier.fromNamespaceAndPath("aimhelper", "bow_trajectory"),
				(graphics, deltaTracker) -> render(graphics)
		);
	}

	private void render(GuiGraphicsExtractor graphics) {
		Minecraft client = Minecraft.getInstance();
		if (client.player == null || client.level == null) {
			state = null;
			lastUpdateTick = Long.MIN_VALUE;
			return;
		}

		if (lastClient != client || lastUpdateTick != client.level.getGameTime()) {
			lastClient = client;
			lastUpdateTick = client.level.getGameTime();
			state = computeState(client);
		}

		if (state == null) {
			return;
		}

		int width = graphics.guiWidth();
		int height = graphics.guiHeight();
		if (state.impact() != null) {
			ScreenPoint point = project(client, state.impact(), width, height);
			if (point != null) {
				drawDot(graphics, point.x(), point.y());
			}
		}

		if (state.leadDirection() != null) {
			Vec3 cameraPosition = client.gameRenderer.mainCamera().position();
			ScreenPoint point = project(client, cameraPosition.add(state.leadDirection().scale(64.0)), width, height);
			if (point != null) {
				drawRing(graphics, point.x(), point.y());
			}
		}
	}

	private static AimState computeState(Minecraft client) {
		Player player = client.player;
		if (!player.isUsingItem()) {
			return null;
		}

		ItemStack usedItem = player.getUseItem();
		if (!(usedItem.getItem() instanceof BowItem)) {
			return null;
		}

		Vec3 eye = player.getEyePosition();
		Vec3 look = player.getViewVector(1.0F).normalize();
		double draw = bowPower(player.getTicksUsingItem());
		if (draw < 0.1) {
			return null;
		}

		double speed = draw * 3.0;
		Vec3 movement = player.getDeltaMovement();
		Vec3 inheritedMotion = new Vec3(
				movement.x,
				player.onGround() ? 0.0 : movement.y,
				movement.z
		);
		Vec3 start = new Vec3(player.getX(), player.getEyeY() - 0.1, player.getZ());
		Vec3 initialVelocity = look.scale(speed).add(inheritedMotion);
		List<Entity> entities = nearbyTargets(player);
		Vec3 impact = simulateArrow(client, player, entities, start, initialVelocity);

		LivingEntity target = chooseTarget(client, player, eye, look, entities);
		Vec3 leadDirection = target == null ? null : solveLead(
				client,
				target,
				start,
				inheritedMotion,
				speed
		);
		return new AimState(impact, leadDirection);
	}

	private static double bowPower(int ticksUsingItem) {
		double draw = Math.max(0.0, ticksUsingItem) / 20.0;
		return Math.min((draw * draw + 2.0 * draw) / 3.0, 1.0);
	}

	private static List<Entity> nearbyTargets(Player player) {
		AABB searchArea = player.getBoundingBox().inflate(MAX_TARGET_DISTANCE);
		List<Entity> result = new ArrayList<>();
		for (Entity entity : player.level().getEntities(player, searchArea, candidate ->
				candidate.isAlive()
						&& !candidate.isSpectator()
						&& candidate.isPickable()
						&& !player.isPassengerOfSameVehicle(candidate))) {
			result.add(entity);
		}
		return result;
	}

	private static Vec3 simulateArrow(
			Minecraft client,
			Player player,
			List<Entity> entities,
			Vec3 start,
			Vec3 initialVelocity
	) {
		Vec3 position = start;
		Vec3 velocity = initialVelocity;

		for (int tick = 0; tick < MAX_FLIGHT_TICKS; tick++) {
			if (isInWater(client, position)) {
				velocity = velocity.scale(WATER_DRAG);
			}
			Vec3 next = position.add(velocity);
			HitResult blockHit = client.level.clipIncludingBorder(new ClipContext(
					position,
					next,
					ClipContext.Block.COLLIDER,
					ClipContext.Fluid.NONE,
					player
			));
			Vec3 segmentEnd = blockHit.getType() == HitResult.Type.MISS
					? next
					: blockHit.getLocation();

			Vec3 entityHit = nearestEntityHit(client, player, entities, position, segmentEnd, tick);
			if (entityHit != null) {
				return entityHit;
			}
			if (blockHit.getType() != HitResult.Type.MISS) {
				return segmentEnd;
			}

			position = next;
			if (!isInWater(client, position)) {
				velocity = velocity.scale(AIR_DRAG);
			}
			velocity = velocity.add(0.0, -ARROW_GRAVITY, 0.0);
		}

		return null;
	}

	private static Vec3 nearestEntityHit(
			Minecraft client,
			Player player,
			List<Entity> entities,
			Vec3 from,
			Vec3 to,
			int tick
	) {
		double margin = Math.min(ENTITY_HITBOX_PAD, Math.max(0.0, (tick - 2) / 20.0));
		Vec3 nearest = null;
		double nearestDistance = Double.MAX_VALUE;

		for (Entity entity : entities) {
			AABB bounds = entity.getBoundingBox();
			Optional<Vec3> intersection = bounds.clip(from, to);
			Vec3 hit;
			if (intersection.isPresent()) {
				hit = intersection.get();
			} else if (margin > 0.0) {
				Optional<Vec3> expandedIntersection = bounds.inflate(margin).clip(from, to);
				if (expandedIntersection.isEmpty()) {
					continue;
				}

				Vec3 expandedHit = expandedIntersection.get();
				Vec3 towardTarget = bounds.getCenter();
				BlockHitResult visibility = client.level.clipIncludingBorder(new ClipContext(
						expandedHit,
						towardTarget,
						ClipContext.Block.COLLIDER,
						ClipContext.Fluid.NONE,
						player
				));
				if (visibility.getType() != HitResult.Type.MISS) {
					towardTarget = visibility.getLocation();
				}

				Optional<Vec3> surfaceIntersection = bounds.clip(expandedHit, towardTarget);
				if (surfaceIntersection.isEmpty()) {
					continue;
				}
				hit = surfaceIntersection.get();
			} else {
				continue;
			}

			double distance = hit.distanceToSqr(from);
			if (distance < nearestDistance) {
				nearest = hit;
				nearestDistance = distance;
			}
		}

		return nearest;
	}

	private static LivingEntity chooseTarget(
			Minecraft client,
			Player player,
			Vec3 eye,
			Vec3 look,
			List<Entity> entities
	) {
		LivingEntity best = null;
		double bestScore = Double.MAX_VALUE;
		double minimumAlignment = Math.cos(Math.toRadians(24.0));

		for (Entity entity : entities) {
			if (!(entity instanceof LivingEntity living)) {
				continue;
			}

			Vec3 center = living.getBoundingBox().getCenter();
			Vec3 offset = center.subtract(eye);
			double distance = offset.length();
			if (distance == 0.0 || distance > MAX_TARGET_DISTANCE) {
				continue;
			}

			double alignment = look.dot(offset.scale(1.0 / distance));
			if (alignment < minimumAlignment) {
				continue;
			}

			HitResult blockHit = client.level.clipIncludingBorder(new ClipContext(
					eye,
					center,
					ClipContext.Block.COLLIDER,
					ClipContext.Fluid.NONE,
					player
			));
			if (blockHit.getType() != HitResult.Type.MISS
					&& blockHit.getLocation().distanceToSqr(eye) < offset.lengthSqr()) {
				continue;
			}

			double score = (1.0 - alignment) * 100.0 + distance * 0.001;
			if (score < bestScore) {
				best = living;
				bestScore = score;
			}
		}

		return best;
	}

	private static Vec3 solveLead(
			Minecraft client,
			LivingEntity target,
			Vec3 start,
			Vec3 inheritedMotion,
			double arrowSpeed
	) {
		Vec3 targetStart = target.getBoundingBox().getCenter();
		Vec3 targetMotion = target.getDeltaMovement();
		boolean startsInWater = isInWater(client, start);
		double drag = startsInWater ? WATER_DRAG : AIR_DRAG;
		double bestError = Double.MAX_VALUE;
		Vec3 bestVelocity = null;

		for (double flightTime = 1.0; flightTime <= MAX_FLIGHT_TICKS; flightTime += 0.05) {
			int fullTicks = (int) flightTime;
			double partialTick = flightTime - fullTicks;
			double fullDragSum = 0.0;
			double dragPower = 1.0;
			for (int i = 0; i < fullTicks; i++) {
				fullDragSum += dragPower;
				dragPower *= drag;
			}

			double dragSum;
			double gravityDrop;
			if (startsInWater) {
				dragSum = drag * (fullDragSum + partialTick * dragPower);
				gravityDrop = ARROW_GRAVITY * drag * (fullTicks - fullDragSum) / (1.0 - drag)
						+ partialTick * ARROW_GRAVITY * drag * fullDragSum;
			} else {
				dragSum = fullDragSum + partialTick * dragPower;
				gravityDrop = ARROW_GRAVITY * (fullTicks - fullDragSum) / (1.0 - drag)
						+ partialTick * ARROW_GRAVITY * fullDragSum;
			}
			Vec3 targetOffset = targetStart.add(targetMotion.scale(flightTime)).subtract(start);
			Vec3 requiredVelocity = new Vec3(
					targetOffset.x / dragSum - inheritedMotion.x,
					(targetOffset.y + gravityDrop) / dragSum - inheritedMotion.y,
					targetOffset.z / dragSum - inheritedMotion.z
			);
			double error = Math.abs(requiredVelocity.length() - arrowSpeed);
			if (error < bestError) {
				bestError = error;
				bestVelocity = requiredVelocity;
			}
		}

		if (bestVelocity == null || bestVelocity.lengthSqr() < 1.0E-8 || bestError > 0.15) {
			return null;
		}
		return bestVelocity.normalize();
	}

	private static boolean isInWater(Minecraft client, Vec3 position) {
		return client.level.getFluidState(net.minecraft.core.BlockPos.containing(position))
				.is(net.minecraft.tags.FluidTags.WATER);
	}

	private static ScreenPoint project(
			Minecraft client,
			Vec3 point,
			int width,
			int height
	) {
		Camera camera = client.gameRenderer.mainCamera();
		Vec3 relative = point.subtract(camera.position());
		double yaw = Math.toRadians(camera.yRot());
		double pitch = Math.toRadians(camera.xRot());
		Vec3 forward = new Vec3(
				-Math.sin(yaw) * Math.cos(pitch),
				-Math.sin(pitch),
				Math.cos(yaw) * Math.cos(pitch)
		);
		Vec3 right = new Vec3(Math.cos(yaw), 0.0, Math.sin(yaw));
		Vec3 up = new Vec3(
				-Math.sin(yaw) * Math.sin(pitch),
				Math.cos(pitch),
				Math.cos(yaw) * Math.sin(pitch)
		);
		double depth = relative.dot(forward);
		if (depth <= 0.05) {
			return null;
		}

		double fov = Math.toRadians(camera.getFov());
		double verticalScale = Math.tan(fov / 2.0);
		double horizontalScale = verticalScale * (double) width / height;
		double screenX = width * 0.5 + relative.dot(right) * width / (2.0 * depth * horizontalScale);
		double screenY = height * 0.5 - relative.dot(up) * height / (2.0 * depth * verticalScale);
		if (!Double.isFinite(screenX) || !Double.isFinite(screenY)
				|| screenX < -24 || screenX > width + 24
				|| screenY < -24 || screenY > height + 24) {
			return null;
		}

		return new ScreenPoint((int) Math.round(screenX), (int) Math.round(screenY));
	}

	private static void drawDot(GuiGraphicsExtractor graphics, int centerX, int centerY) {
		graphics.fill(centerX - 2, centerY - 2, centerX + 3, centerY + 3, MARKER_COLOR);
	}

	private static void drawRing(GuiGraphicsExtractor graphics, int centerX, int centerY) {
		final int radius = 8;
		final int thickness = 2;
		for (int degrees = 0; degrees < 360; degrees += 6) {
			double angle = Math.toRadians(degrees);
			int x = centerX + (int) Math.round(Math.cos(angle) * radius);
			int y = centerY + (int) Math.round(Math.sin(angle) * radius);
			graphics.fill(
					x - thickness / 2,
					y - thickness / 2,
					x + (thickness + 1) / 2,
					y + (thickness + 1) / 2,
					MARKER_COLOR
			);
		}
	}

	private record AimState(Vec3 impact, Vec3 leadDirection) {
	}

	private record ScreenPoint(int x, int y) {
	}
}
